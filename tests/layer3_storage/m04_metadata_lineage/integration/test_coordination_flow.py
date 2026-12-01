"""End-to-end L3-M04 coordination on a SQLite twin of ``layer3_catalog``.

intake → batched planning → reference receipt → outbox dispatch → store results → completion
receipt, plus retry, timeout, lease fencing and lifecycle paths.
"""

from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    CoordinateMaterialization,
    CoordinationSettings,
    ReconcileJobs,
)
from data_platform.layer3_storage.m04_metadata_lineage.composition import (
    MetadataLineageComposition,
    compose_metadata_lineage,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.errors import (
    IntegrityError,
    StaleFenceError,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
    Omission,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.audit import (
    AllowlistedPurposeAuthorizer,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.coordination import (
    SqlCatalogUnitOfWork,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    CATALOG,
    JOBS,
    LINEAGE_EDGES,
    MANIFEST_ENTRIES,
    OUTBOX,
    RECEIPTS,
    ROUTES,
    STORE_RESULTS,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    ManifestIntakeRequestV1,
    MaterializationRouteV1,
    RouteResultV1,
    StatusQueryV1,
)

pytestmark = pytest.mark.integration
H = "a" * 64
ITEM_ROOT = "c" * 64


class Reader:
    def __init__(self, lifecycle: str = "PUBLISHED") -> None:
        self.lifecycle = lifecycle

    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1",
            0,
            self.lifecycle,  # type: ignore[arg-type]
            "PARTIAL",
            "quality-1",
            H,
            (
                ManifestEntry(
                    "text-1", 1, "NORMALIZED_TEXT", H, True, True, "L2-M04", ("asset-1",)
                ),
                ManifestEntry(
                    "sem-1",
                    1,
                    "SEMANTIC_ARTIFACTS",
                    H,
                    True,
                    True,
                    "L2-M06",
                    ("asset-1",),
                    ("ev-1", "ev-2"),
                ),
                ManifestEntry("emb-1", 1, "EMBEDDING_SETS", H, True, True, "L2-M07"),
                ManifestEntry("text-2", 1, "NORMALIZED_TEXT", H, False, True, "L2-M04"),
            ),
            (Omission("SEMANTIC_ARTIFACTS", "sem-9", "REVIEW_PENDING", 2, H),),
        )


class Clock:
    def __init__(self) -> None:
        self.value = datetime(2026, 11, 21, 8, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.value


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine: Engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _compose(
    sessions: sessionmaker[Session],
    published: list[tuple[str, Mapping[str, Any]]] | None = None,
    reader: Reader | None = None,
) -> MetadataLineageComposition:
    def publish(event_type: str, payload: Mapping[str, Any]) -> None:
        assert published is not None
        published.append((event_type, payload))

    return compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=reader or Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=None if published is None else publish,
        settings=CoordinationSettings(plan_batch=2, dispatch_batch=2),
    )


def _intake(composition: MetadataLineageComposition) -> str:
    result = composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id="org-a",
            correlation_id="corr-1",
            trigger="EVENT",
            manifest_id="manifest-1",
            manifest_version=1,
            manifest_checksum=H,
        )
    )
    assert result.status == "REGISTERED"
    return str(result.job_id)


def _run_coordinator(coordinate: CoordinateMaterialization) -> list[str]:
    phases: list[str] = []
    for _ in range(20):
        summary = coordinate.execute("worker-a")
        if summary.status == "IDLE":
            break
        phases.append(str(summary.phase))
    return phases


def _scalar(sessions: sessionmaker[Session], query: Any) -> Any:
    with sessions() as session:
        return session.execute(query).scalar_one()


def _routes(sessions: sessionmaker[Session]) -> list[dict[str, Any]]:
    with sessions() as session:
        return [dict(row) for row in session.execute(select(ROUTES)).mappings()]


def _verified(route: Mapping[str, Any], attempt: int = 0) -> RouteResultV1:
    return RouteResultV1(
        organization_id="org-a",
        route_id=route["route_key"],
        store_module=route["store_module"],
        attempt=attempt,
        state="VERIFIED",
        item_count=3,
        item_root=ITEM_ROOT,
    )


def test_manifest_flows_from_intake_to_completed_receipt(
    sessions: sessionmaker[Session],
) -> None:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = _compose(sessions, published)
    job_id = _intake(composition)
    assert composition.coordinate is not None
    assert _run_coordinator(composition.coordinate)[-1] == "WAITING"

    routes = _routes(sessions)
    assert sorted((row["artifact_id"], row["store_module"]) for row in routes) == [
        ("emb-1", "L3-M02"),
        ("sem-1", "L3-M01"),
        ("text-1", "L3-M01"),
    ]
    assert {row["state"] for row in routes} == {"QUEUED"}
    assert _scalar(sessions, select(JOBS.c.planned_entry_count)) == 4

    # Reference receipt exists BEFORE any store write and validates job-scoped references.
    authority = composition.authority
    assert authority is not None
    reference = authority.read_reference_receipt(organization_id="org-a", job_id=job_id)
    assert reference is not None and reference["state"] == "ISSUED"

    def validate(ids: tuple[str, ...], root: str = reference["reference_root"]) -> Any:
        return authority.validate_references(
            organization_id="org-a",
            receipt_id=reference["receipt_id"],
            receipt_checksum=reference["receipt_checksum"],
            reference_set_root=root,
            reference_ids=ids,
        )

    assert validate(("asset-1", "ev-1", "sem-1"))["valid"] is True
    assert validate(("asset-1", "unknown"))["safe_code"] == "REFERENCE_NOT_REGISTERED"
    assert validate(("asset-1",), "d" * 64)["safe_code"] == "REFERENCE_ROOT_MISMATCH"
    assert (
        authority.register_evidence(
            organization_id="org-a",
            receipt_id=reference["receipt_id"],
            receipt_checksum=reference["receipt_checksum"],
            evidence_ids=("late-ev",),
        )
        == 1
    )
    assert validate(("late-ev",))["valid"] is True

    # Outbox relay publishes exact route contracts and marks routes DISPATCHED.
    assert composition.publish_outbox is not None
    relay = composition.publish_outbox.execute()
    assert relay["published"] == 3
    messages = _expand(payload for _, payload in published)
    assert {message.reference_validation_receipt.receipt_id for message in messages} == {
        reference["receipt_id"]
    }
    assert {message.scope_key for message in messages} == {"scope-a"}
    assert {row["state"] for row in _routes(sessions)} == {"DISPATCHED"}
    assert composition.publish_outbox.execute()["published"] == 0

    # Store checkpoints resolve through real routes now.
    first = routes[0]
    authority.acknowledge_page(
        route_id=first["route_key"], organization_id="org-a", page_number=1, item_root=H,
        item_count=3,
    )  # fmt: skip
    authority.acknowledge_page(
        route_id=first["route_key"], organization_id="org-a", page_number=1, item_root=H
    )
    checkpoint = authority.read_checkpoint(route_id=first["route_key"], organization_id="org-a")
    assert checkpoint is not None
    assert (checkpoint["last_committed_page"], checkpoint["accumulated_count"]) == (1, 3)

    assert composition.record_route_result is not None
    for route in routes[:-1]:
        ack = composition.record_route_result.execute(_verified(route))
        assert (ack.status, ack.job_phase) == ("ACCEPTED", "WAITING")
    ack = composition.record_route_result.execute(_verified(routes[-1]))
    assert (ack.status, ack.job_phase) == ("ACCEPTED", "DONE")
    assert composition.record_route_result.execute(_verified(routes[0])).status == "UNCHANGED"
    with pytest.raises(IntegrityError):
        composition.record_route_result.execute(
            _verified(routes[0]).model_copy(update={"item_root": "e" * 64})
        )

    assert _scalar(sessions, select(JOBS.c.state)) == "COMPLETED"
    with sessions() as session:
        receipt = session.execute(select(RECEIPTS)).mappings().one()
        stores = {
            row["store_module"]: row["state"]
            for row in session.execute(select(STORE_RESULTS)).mappings()
        }
        entries = {
            row["artifact_id"]: row["state"]
            for row in session.execute(select(MANIFEST_ENTRIES)).mappings()
        }
        edges = dict(
            session.execute(
                select(LINEAGE_EDGES.c.edge_kind, func.count()).group_by(LINEAGE_EDGES.c.edge_kind)
            ).all()
        )
        catalog_count = session.execute(select(func.count()).select_from(CATALOG)).scalar_one()
    assert receipt["state"] == "COMPLETED"
    assert (receipt["required_entry_count"], receipt["verified_entry_count"]) == (3, 3)
    assert receipt["omissions"] == {"SEMANTIC_ARTIFACTS": 2}
    assert receipt["reference_root"] == reference["reference_root"]
    # M06 semantics are curated-only, so the graph store is not applicable to this manifest.
    assert stores == {"L3-M01": "VERIFIED", "L3-M02": "VERIFIED", "L3-M03": "NOT_APPLICABLE"}
    assert entries == {
        "text-1": "INDEXED",
        "sem-1": "INDEXED",
        "emb-1": "INDEXED",
        "text-2": "OMITTED",
    }
    assert edges["MATERIALIZED_FROM"] == 3
    assert edges["GOVERNED_BY_MANIFEST"] == 3
    assert edges["SUPPORTED_BY"] == 2
    assert catalog_count == 3

    # The completion receipt is what M02 visibility reads; the M04 status reflects the end state.
    assert authority.read_receipt(organization_id="org-a", receipt_id=receipt["receipt_id"])
    status = composition.read_status.execute(
        StatusQueryV1(
            organization_id="org-a",
            correlation_id="corr-2",
            principal_id="operator",
            purpose_code="OPERATIONS_STATUS",
        )
    )
    assert (status.queue_depth, status.retryable_jobs) == (0, 0)


def test_retryable_failure_requeues_only_failed_routes_with_new_attempt(
    sessions: sessionmaker[Session],
) -> None:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = _compose(sessions, published)
    _intake(composition)
    assert composition.coordinate and composition.publish_outbox and composition.record_route_result
    _run_coordinator(composition.coordinate)
    composition.publish_outbox.execute()
    routes = sorted(_routes(sessions), key=lambda row: row["route_key"])
    failed, *rest = routes
    for route in rest:
        composition.record_route_result.execute(_verified(route))
    ack = composition.record_route_result.execute(
        RouteResultV1(
            organization_id="org-a",
            route_id=failed["route_key"],
            store_module=failed["store_module"],
            attempt=0,
            state="FAILED_RETRYABLE",
            safe_error_code="L3-STORE-UNAVAILABLE",
        )
    )
    assert ack.job_phase == "WAITING"
    assert _scalar(sessions, select(JOBS.c.state)) == "FAILED_RETRYABLE"
    assert composition.coordinate.execute("worker-a").status == "IDLE"  # backoff not elapsed

    with sessions() as session:
        session.execute(update(JOBS).values(next_retry_at=datetime(2000, 1, 1, tzinfo=UTC)))
        session.commit()
    _run_coordinator(composition.coordinate)
    assert composition.publish_outbox.execute()["published"] == 1
    after = {row["route_key"]: row for row in _routes(sessions)}
    assert (after[failed["route_key"]]["state"], after[failed["route_key"]]["attempt"]) == (
        "DISPATCHED",
        1,
    )
    assert {after[row["route_key"]]["state"] for row in rest} == {"VERIFIED"}
    assert composition.record_route_result.execute(_verified(failed, 0)).status == "STALE"
    final = composition.record_route_result.execute(_verified(failed, 1))
    assert final.job_phase == "DONE"
    assert _scalar(sessions, select(JOBS.c.state)) == "COMPLETED"
    assert _scalar(sessions, select(JOBS.c.attempt)) == 1
    assert _scalar(sessions, select(func.count()).select_from(OUTBOX)) == 4


def test_integrity_failure_blocks_completion_receipt(sessions: sessionmaker[Session]) -> None:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = _compose(sessions, published)
    _intake(composition)
    assert composition.coordinate and composition.publish_outbox and composition.record_route_result
    _run_coordinator(composition.coordinate)
    composition.publish_outbox.execute()
    route, *rest = _routes(sessions)
    composition.record_route_result.execute(
        RouteResultV1(
            organization_id="org-a",
            route_id=route["route_key"],
            store_module=route["store_module"],
            attempt=0,
            state="FAILED_INTEGRITY",
            safe_error_code="L3-M01-INTEGRITY-CONFLICT",
        )
    )
    for other in rest:
        composition.record_route_result.execute(_verified(other))
    assert _scalar(sessions, select(JOBS.c.state)) == "FAILED_INTEGRITY"
    assert _scalar(sessions, select(func.count()).select_from(RECEIPTS)) == 0


def test_silent_dispatched_routes_time_out_and_become_retryable(
    sessions: sessionmaker[Session],
) -> None:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = _compose(sessions, published)
    _intake(composition)
    assert composition.coordinate and composition.publish_outbox
    _run_coordinator(composition.coordinate)
    composition.publish_outbox.execute()
    clock = Clock()
    clock.value = datetime.now(UTC) + timedelta(hours=2)
    result = ReconcileJobs(SqlCatalogUnitOfWork(sessions), clock=clock).execute()
    assert result["timed_out_routes"] == 3
    assert {row["safe_error_code"] for row in _routes(sessions)} == {"ROUTE_TIMEOUT"}
    assert _scalar(sessions, select(JOBS.c.state)) == "FAILED_RETRYABLE"


def test_routes_wait_in_outbox_without_a_publisher(sessions: sessionmaker[Session]) -> None:
    composition = _compose(sessions)
    _intake(composition)
    assert composition.coordinate and composition.publish_outbox and composition.reconcile
    _run_coordinator(composition.coordinate)
    assert composition.publish_outbox.execute()["status"] == "NO_PUBLISHER"
    assert composition.reconcile.execute()["timed_out_routes"] == 0
    assert {row["state"] for row in _routes(sessions)} == {"QUEUED"}
    assert _scalar(sessions, select(JOBS.c.state)) == "RUNNING"


def test_superseded_manifest_is_not_materialized(sessions: sessionmaker[Session]) -> None:
    composition = _compose(sessions, reader=Reader("SUPERSEDED"))
    _intake(composition)
    assert composition.coordinate is not None
    assert _run_coordinator(composition.coordinate) == ["DONE"]
    assert _scalar(sessions, select(JOBS.c.state)) == "SUPERSEDED_BEFORE_SYNC"
    assert _routes(sessions) == []


def test_lease_is_fenced_and_expired_planning_is_resumed(
    sessions: sessionmaker[Session],
) -> None:
    composition = _compose(sessions)
    _intake(composition)
    clock = Clock()
    clock.value = datetime.now(UTC)
    unit_of_work = SqlCatalogUnitOfWork(sessions)
    with unit_of_work() as repository:
        claimed = repository.claim_work("worker-a", clock(), timedelta(minutes=1))
        assert claimed is not None
    with unit_of_work() as repository:
        assert repository.claim_work("worker-b", clock(), timedelta(minutes=1)) is None
    lease = claimed.lease
    stale = type(lease)("worker-a", lease.revision, lease.fence - 1, clock())
    with pytest.raises(StaleFenceError), unit_of_work() as repository:
        repository.hold_lease(claimed.job_id, stale, clock(), timedelta(minutes=1))
    # worker-a crashes mid-planning; after the lease expires another worker resumes it.
    resumed = CoordinateMaterialization(
        unit_of_work,
        CoordinationSettings(plan_batch=2, dispatch_batch=2),
        clock=lambda: clock.value + timedelta(minutes=5),
    )
    phases = _run_coordinator(resumed)
    assert phases[-1] == "WAITING"
    assert len(_routes(sessions)) == 3


def _expand(payloads: Any) -> list[MaterializationRouteV1]:
    """Outbox payloads → routes (a bundle row carries several single-page routes)."""
    routes: list[MaterializationRouteV1] = []
    for payload in payloads:
        for item in payload.get("routes", [payload]):
            routes.append(MaterializationRouteV1.model_validate(item))
    return routes
