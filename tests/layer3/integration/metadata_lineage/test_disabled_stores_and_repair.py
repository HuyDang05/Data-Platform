"""L3-M04 with a deliberately disabled store, and REPAIR of failed routes in a running job.

SQLite twin of ``layer3_catalog``; stores are simulated by reporting route results.
"""

from collections.abc import Iterator, Mapping
from typing import Any

import pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3.metadata_lineage.application.commands import CoordinationSettings
from data_platform.layer3.metadata_lineage.composition import (
    MetadataLineageComposition,
    compose_metadata_lineage,
)
from data_platform.layer3.metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3.metadata_lineage.infrastructure.audit import (
    AllowlistedPurposeAuthorizer,
)
from data_platform.layer3.metadata_lineage.infrastructure.db.models import JOBS, ROUTES, Base
from data_platform.layer3.metadata_lineage.infrastructure.db.runtime import CatalogRuntime
from data_platform.layer3.metadata_lineage.public.v1 import (
    ManifestIntakeRequestV1,
    MaterializationRouteV1,
    RouteResultV1,
)
from data_platform.layer3.metadata_lineage.public.v1.resync import ResyncCommandV1

pytestmark = pytest.mark.integration
ORG = "org-a"
CHECKSUM = "f" * 64


class Reader:
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1", 0, "PUBLISHED", "COMPLETE", "quality-1", "b" * 64,
            (
                ManifestEntry("text-1", 1, "NORMALIZED_TEXT", "c" * 64, True, True, "L2-M04",
                              ("asset-1",)),
                ManifestEntry("chunks-1", 1, "CHUNK_SETS", "d" * 64, True, True, "L2-M07",
                              ("asset-1",)),
            ),
        )  # fmt: skip


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _compose(
    sessions: sessionmaker[Session], disabled: frozenset[str]
) -> tuple[MetadataLineageComposition, list[Mapping[str, Any]]]:
    published: list[Mapping[str, Any]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: published.append(payload),
        settings=CoordinationSettings(disabled_stores=disabled),
    )
    return composition, published


def _register_and_dispatch(composition: MetadataLineageComposition) -> None:
    assert composition.register_manifest and composition.coordinate
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG,
            correlation_id="c",
            trigger="EVENT",
            manifest_id="m1",
            manifest_version=1,
            manifest_checksum=CHECKSUM,
        )
    )
    _drain(composition)


def _drain(composition: MetadataLineageComposition) -> None:
    assert composition.coordinate
    for _ in range(20):
        if composition.coordinate.execute("w").status == "IDLE":
            return


def _report(
    composition: MetadataLineageComposition, published: list[Any], state: str = "VERIFIED"
) -> None:
    assert composition.publish_outbox and composition.record_route_result
    published.clear()
    composition.publish_outbox.execute()
    for payload in published:
        route = MaterializationRouteV1.model_validate(payload)
        composition.record_route_result.execute(
            RouteResultV1(
                organization_id=ORG,
                route_id=route.route_id,
                store_module=route.target_module,
                attempt=route.attempt,
                state=state,  # type: ignore[arg-type]
                item_count=1 if state == "VERIFIED" else 0,
                item_root="e" * 64 if state == "VERIFIED" else None,
                safe_error_code=None if state == "VERIFIED" else "L3-M01-TEST",
            )
        )


def _job_state(sessions: sessionmaker[Session]) -> tuple[str, str]:
    with sessions() as session:
        row = session.execute(select(JOBS.c.state, JOBS.c.phase)).one()
    return str(row.state), str(row.phase)


def _routes(sessions: sessionmaker[Session]) -> list[tuple[str, str, int]]:
    with sessions() as session:
        rows = session.execute(
            select(ROUTES.c.store_module, ROUTES.c.state, ROUTES.c.attempt).order_by(
                ROUTES.c.store_module
            )
        ).all()
    return [(str(r.store_module), str(r.state), int(r.attempt)) for r in rows]


def test_a_disabled_store_gets_no_route_and_does_not_block_completion(
    sessions: sessionmaker[Session],
) -> None:
    composition, published = _compose(sessions, frozenset({"L3-M02"}))
    _register_and_dispatch(composition)
    assert [store for store, _, _ in _routes(sessions)] == ["L3-M01"]  # CHUNK_SETS: no route
    _report(composition, published)
    assert _job_state(sessions) == ("COMPLETED", "DONE")


def test_routes_planned_before_the_store_was_disabled_do_not_block_completion(
    sessions: sessionmaker[Session],
) -> None:
    enabled, _ = _compose(sessions, frozenset())
    _register_and_dispatch(enabled)
    assert {store for store, _, _ in _routes(sessions)} == {"L3-M01", "L3-M02"}
    composition, published = _compose(sessions, frozenset({"L3-M02"}))
    with sessions.begin() as session:  # the old outbox rows were already relayed
        session.execute(update(ROUTES).values(state="QUEUED"))
    _drain(composition)
    _report_pending_m01(composition, sessions, published)
    assert _job_state(sessions) == ("COMPLETED", "DONE")
    assert ("L3-M02", "QUEUED", 0) in _routes(sessions)  # left untouched, just not awaited


def _report_pending_m01(
    composition: MetadataLineageComposition, sessions: sessionmaker[Session], published: list[Any]
) -> None:
    assert composition.record_route_result
    with sessions() as session:
        rows = session.execute(
            select(ROUTES.c.route_key, ROUTES.c.attempt).where(ROUTES.c.store_module == "L3-M01")
        ).all()
    for row in rows:
        composition.record_route_result.execute(
            RouteResultV1(
                organization_id=ORG,
                route_id=row.route_key,
                store_module="L3-M01",
                attempt=row.attempt,
                state="VERIFIED",
                item_count=1,
                item_root="e" * 64,
            )
        )


def _report_store(
    composition: MetadataLineageComposition, published: list[Any], store: str, state: str
) -> None:
    """Relay the outbox, then report a result only for routes of ``store``."""
    assert composition.publish_outbox and composition.record_route_result
    published.clear()
    composition.publish_outbox.execute()
    for payload in published:
        route = MaterializationRouteV1.model_validate(payload)
        if route.target_module != store:
            continue
        verified = state == "VERIFIED"
        composition.record_route_result.execute(
            RouteResultV1(
                organization_id=ORG,
                route_id=route.route_id,
                store_module=route.target_module,
                attempt=route.attempt,
                state=state,  # type: ignore[arg-type]
                item_count=1 if verified else 0,
                item_root="e" * 64 if verified else None,
                safe_error_code=None if verified else "L3-M01-TEST",
            )
        )


def test_repair_redispatches_failed_routes_of_a_running_job(
    sessions: sessionmaker[Session],
) -> None:
    composition, published = _compose(sessions, frozenset())
    _register_and_dispatch(composition)
    _report_store(composition, published, "L3-M01", "FAILED_INTEGRITY")
    # The M02 route is still pending, so the job keeps RUNNING with one failed route.
    assert _job_state(sessions)[0] == "RUNNING"
    assert ("L3-M01", "FAILED_INTEGRITY", 0) in _routes(sessions)

    assert composition.resync_manifest and composition.process_resyncs
    composition.resync_manifest.execute(
        ResyncCommandV1(
            organization_id=ORG,
            correlation_id="c",
            principal_id="operator",
            purpose_code="OPERATIONS_RESYNC",
            reason_code="FIXED_STORE_BUG",
            mode="REPAIR",
            manifest_id="m1",
            idempotency_key="repair-1",
        )
    )
    counts = composition.process_resyncs.execute()
    assert (counts["completed"], counts["repaired"]) == (1, 1)
    assert ("L3-M01", "PLANNED", 1) in _routes(sessions)  # a new attempt: late results are STALE
    _drain(composition)
    _report_store(composition, published, "L3-M01", "VERIFIED")
    assert _job_state(sessions)[0] == "RUNNING"  # M02 still owes its route
    _report_pending("L3-M02", composition, sessions)
    assert _job_state(sessions) == ("COMPLETED", "DONE")


def _report_pending(
    store: str, composition: MetadataLineageComposition, sessions: sessionmaker[Session]
) -> None:
    assert composition.record_route_result
    with sessions() as session:
        rows = session.execute(
            select(ROUTES.c.route_key, ROUTES.c.attempt).where(ROUTES.c.store_module == store)
        ).all()
    for row in rows:
        composition.record_route_result.execute(
            RouteResultV1(
                organization_id=ORG,
                route_id=row.route_key,
                store_module=store,
                attempt=row.attempt,
                state="VERIFIED",
                item_count=1,
                item_root="e" * 64,
            )
        )
