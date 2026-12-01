"""L3-M04 reconciliation with the L2-M08 manifest cursor, lifecycle application and resyncs.

SQLite twin of ``layer3_catalog``; the feed and the exact reader are in-test stand-ins for the
public L2-M08 V2 surface (the real cursor is covered by the L2-M08 integration tests).
"""

from collections.abc import Iterator, Mapping
from typing import Any

import pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    FEED_CURSOR_KIND,
    CoordinationSettings,
)
from data_platform.layer3_storage.m04_metadata_lineage.composition import (
    MetadataLineageComposition,
    compose_metadata_lineage,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.audit import (
    AllowlistedPurposeAuthorizer,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    JOBS,
    MANIFESTS,
    OUTBOX,
    RECONCILIATION_CURSORS,
    RESYNC_REQUESTS,
    ROUTES,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.ports.manifest_reader import (
    FeedItem,
    FeedPage,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    ManifestLifecycleCommandV1,
    ResyncCommandV1,
)

pytestmark = pytest.mark.integration
ORG = "org-a"


def _checksum(manifest_id: str) -> str:
    return (manifest_id.encode().hex() * 64)[:64]


class Owner:
    """In-test L2-M08: an ordered manifest list with mutable lifecycles."""

    def __init__(self) -> None:
        self.manifests: dict[str, str] = {}  # manifest_id → lifecycle (insertion ordered)
        self.list_calls = 0

    def publish(self, manifest_id: str, lifecycle: str = "PUBLISHED") -> None:
        self.manifests[manifest_id] = lifecycle

    # -- ManifestFeed ------------------------------------------------------------------
    def list_published(self, organization_id: str, cursor: str | None, page_size: int) -> FeedPage:
        self.list_calls += 1
        ids = list(self.manifests)
        start = 0 if cursor is None else int(cursor) + 1
        chosen = ids[start : start + page_size]
        return FeedPage(
            tuple(
                FeedItem(
                    manifest_id, 1, _checksum(manifest_id), "scope-a",
                    self.manifests[manifest_id],  # type: ignore[arg-type]
                )
                for manifest_id in chosen
            ),
            None if not chosen else str(ids.index(chosen[-1])),
        )  # fmt: skip

    def read_lifecycles(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, Any]]:
        return {mid: (1, self.manifests[mid]) for mid in manifest_ids if mid in self.manifests}

    # -- ManifestReader ----------------------------------------------------------------
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        if checksum != _checksum(manifest_id):
            raise ValueError("M08_MANIFEST_BINDING_MISMATCH")
        return ManifestSnapshot(
            ManifestIdentity(organization_id, f"scope-{manifest_id}", manifest_id, version,
                             checksum),
            "run-1", 0, self.manifests[manifest_id], "COMPLETE", "quality-1", "b" * 64,
            (ManifestEntry(f"text-{manifest_id}", 1, "NORMALIZED_TEXT", "c" * 64, True, True,
                           "L2-M04", ("asset-1",)),),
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
    sessions: sessionmaker[Session], owner: Owner, published: list[Any] | None = None
) -> MetadataLineageComposition:
    def publish(event: str, payload: Mapping[str, Any]) -> None:
        if published is not None:
            published.append(payload)

    return compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=owner,
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=publish,
        manifest_feed=owner,
        settings=CoordinationSettings(),
    )


def _jobs(sessions: sessionmaker[Session]) -> dict[str, str]:
    with sessions() as session:
        return dict(session.execute(select(JOBS.c.manifest_id, JOBS.c.state)).tuples().all())


def _drain(composition: MetadataLineageComposition) -> None:
    assert composition.coordinate is not None and composition.publish_outbox is not None
    for _ in range(20):
        if composition.coordinate.execute("worker-a").status == "IDLE":
            break


def test_sync_registers_new_published_manifests_once_and_keeps_its_cursor(
    sessions: sessionmaker[Session],
) -> None:
    owner = Owner()
    owner.publish("m1")
    owner.publish("m0", "SUPERSEDED")  # never synced and no longer current: skipped
    owner.publish("m2")
    composition = _compose(sessions, owner)
    sync = composition.sync_manifests
    assert sync is not None

    first = sync.execute((ORG,))
    assert (first.scanned, first.registered, first.skipped) == (3, 2, 1), first.as_dict()
    assert set(_jobs(sessions)) == {"m1", "m2"}
    with sessions() as session:
        cursor = session.execute(
            select(RECONCILIATION_CURSORS.c.opaque_cursor).where(
                RECONCILIATION_CURSORS.c.cursor_kind == FEED_CURSOR_KIND
            )
        ).scalar_one()
    assert cursor == "2"

    again = sync.execute((ORG,))  # caught up: nothing re-read, nothing re-registered
    assert (again.scanned, again.registered) == (0, 0)
    owner.publish("m3")
    assert sync.execute((ORG,)).registered == 1
    full = sync.execute((ORG,), full=True)  # safety rescan: idempotent
    assert (full.scanned, full.registered, full.unchanged) == (4, 0, 3)


def test_revoke_stops_the_job_and_cancels_undispatched_routes(
    sessions: sessionmaker[Session],
) -> None:
    owner = Owner()
    owner.publish("m1")
    owner.publish("m2")
    composition = _compose(sessions, owner)
    assert composition.sync_manifests is not None
    composition.sync_manifests.execute((ORG,))
    _drain(composition)  # m1 and m2 now RUNNING with a QUEUED route + pending outbox entry
    assert set(_jobs(sessions).values()) == {"RUNNING"}

    owner.publish("m1", "REVOKED")
    summary = composition.sync_manifests.execute((ORG,))
    assert summary.lifecycle_applied == 1, summary.as_dict()
    assert _jobs(sessions) == {"m1": "REVOKED", "m2": "RUNNING"}
    with sessions() as session:
        lifecycle = session.execute(
            select(MANIFESTS.c.lifecycle).where(MANIFESTS.c.manifest_id == "m1")
        ).scalar_one()
        states = dict(
            session.execute(
                select(ROUTES.c.artifact_id, OUTBOX.c.state).join(
                    OUTBOX, OUTBOX.c.aggregate_id == ROUTES.c.route_key
                )
            )
            .tuples()
            .all()
        )
    assert lifecycle == "REVOKED"
    assert states == {"text-m1": "CANCELLED", "text-m2": "PENDING"}
    # A published dispatch for the revoked job is never relayed to a store.
    published: list[Any] = []
    relay = _compose(sessions, owner, published).publish_outbox
    assert relay is not None
    relay.execute()
    assert [item["artifact_id"] for item in published] == ["text-m2"]

    # REVOKED is final: a later SUPERSEDED observation never downgrades it.
    assert composition.apply_lifecycle is not None
    result = composition.apply_lifecycle.execute(
        ManifestLifecycleCommandV1(
            organization_id=ORG,
            correlation_id="c",
            manifest_id="m1",
            manifest_version=1,
            lifecycle="SUPERSEDED",
        )
    )
    assert result.job_state == "REVOKED"


def test_superseded_before_it_started_is_closed_without_work(
    sessions: sessionmaker[Session],
) -> None:
    owner = Owner()
    owner.publish("m1")
    composition = _compose(sessions, owner)
    assert composition.sync_manifests is not None
    composition.sync_manifests.execute((ORG,))
    owner.publish("m1", "SUPERSEDED")
    composition.sync_manifests.execute((ORG,))
    assert _jobs(sessions) == {"m1": "SUPERSEDED_BEFORE_SYNC"}


def _resync(composition: MetadataLineageComposition, mode: str, key: str, **selector: Any) -> str:
    assert composition.resync_manifest is not None
    return str(
        composition.resync_manifest.execute(
            ResyncCommandV1(
                organization_id=ORG,
                correlation_id="corr",
                principal_id="operator-1",
                purpose_code="OPERATIONS_RESYNC",
                reason_code="RUNBOOK",
                mode=mode,  # type: ignore[arg-type]
                idempotency_key=key,
                **selector,
            )
        ).resync_id
    )


def test_resync_verify_repair_and_rebuild(sessions: sessionmaker[Session]) -> None:
    owner = Owner()
    owner.publish("m1")
    composition = _compose(sessions, owner)
    assert composition.sync_manifests and composition.process_resyncs
    composition.sync_manifests.execute((ORG,))
    _drain(composition)
    with sessions.begin() as session:  # the store reported an integrity failure
        session.execute(update(ROUTES).values(state="FAILED_INTEGRITY"))
        session.execute(update(JOBS).values(state="FAILED_INTEGRITY", phase="DONE"))

    ids = {
        "verify": _resync(composition, "VERIFY_ONLY", "k1", manifest_id="m1"),
        "repair": _resync(composition, "REPAIR", "k2", manifest_id="m1"),
        "rebuild": _resync(composition, "REBUILD_TEST", "k3", manifest_id="m1"),
        "missing": _resync(composition, "VERIFY_ONLY", "k4", manifest_id="nope"),
    }
    counts = composition.process_resyncs.execute()
    assert (counts["claimed"], counts["repaired"]) == (4, 1)
    with sessions() as session:
        rows = {
            row.resync_id: (row.state, row.safe_error_code)
            for row in session.execute(select(RESYNC_REQUESTS))
        }
        job = session.execute(select(JOBS.c.state, JOBS.c.attempt)).one()
        route = session.execute(select(ROUTES.c.state)).scalar_one()
    assert rows[ids["verify"]] == ("FAILED", "L3-M04-RESYNC-JOB-FAILED_INTEGRITY")
    assert rows[ids["repair"]] == ("COMPLETED", None)
    assert rows[ids["rebuild"]] == ("REBUILD_NOT_POSSIBLE", "L3-M04-REBUILD-NOT-SUPPORTED")
    assert rows[ids["missing"]] == ("FAILED", "L3-M04-RESYNC-TARGET-NOT-FOUND")
    assert (job.state, job.attempt, route) == ("FAILED_RETRYABLE", 0, "FAILED_RETRYABLE")
    assert composition.process_resyncs.execute()["claimed"] == 0  # each request runs once

    _drain(composition)  # the re-armed job is claimable now and re-dispatches its route
    with sessions() as session:
        assert session.execute(select(ROUTES.c.state, ROUTES.c.attempt)).one() == ("QUEUED", 1)
        assert session.execute(select(JOBS.c.state)).scalar_one() == "RUNNING"
