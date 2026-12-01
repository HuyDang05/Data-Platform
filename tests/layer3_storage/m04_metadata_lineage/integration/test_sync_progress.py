"""L3-M04 reports per-manifest sync progress: route counts per store for the latest jobs."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.queries import ReadStatus
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    JOBS,
    MANIFESTS,
    ROUTES,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.repositories import (
    SqlCatalogRepository,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import StatusQueryV1

pytestmark = pytest.mark.integration
ORG = "org-a"
NOW = datetime(2026, 11, 30, 2, 0, tzinfo=UTC)


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _manifest(scope: str, manifest_id: str, checksum: str) -> dict[str, object]:
    return {
        "organization_id": ORG,
        "scope_key": scope,
        "manifest_id": manifest_id,
        "manifest_version": 1,
        "manifest_checksum": checksum,
        "root_run_id": "run",
        "generation": 0,
        "lifecycle": "PUBLISHED",
        "completeness": "COMPLETE",
        "quality_report_id": "q",
        "lineage_root": "2" * 64,
        "entry_root": "3" * 64,
        "registered_at": NOW,
    }


def _job(job_id: str, manifest_id: str, checksum: str, state: str, phase: str, age: int) -> dict:
    return {
        "job_id": job_id,
        "organization_id": ORG,
        "manifest_id": manifest_id,
        "manifest_version": 1,
        "manifest_checksum": checksum,
        "state": state,
        "attempt": 0,
        "lease_revision": 0,
        "fence": 0,
        "phase": phase,
        "planned_entry_count": 4,
        "created_at": NOW - timedelta(minutes=10),
        "updated_at": NOW - timedelta(minutes=age),
    }


def _route(job_id: str, index: int, store: str, state: str) -> dict[str, object]:
    return {
        "route_key": f"{job_id}-{store}-{index}",
        "job_id": job_id,
        "store_module": store,
        "artifact_id": f"art-{index}",
        "artifact_version": 1,
        "artifact_checksum": "4" * 64,
        "state": state,
        "group_kind": "NORMALIZED_RECORDS",
        "producer_module": "L2-M04",
        "attempt": 0,
    }


def _seed(session: Session) -> None:
    session.execute(
        insert(MANIFESTS),
        [
            _manifest("scope-mongo", "m-mongo", "a" * 64),
            _manifest("scope-file", "m-file", "b" * 64),
        ],
    )
    session.execute(
        insert(JOBS),
        [
            _job("job-mongo", "m-mongo", "a" * 64, "RUNNING", "WAITING", 0),
            _job("job-file", "m-file", "b" * 64, "COMPLETED", "DONE", 5),
        ],
    )
    session.execute(
        insert(ROUTES),
        [
            _route("job-mongo", 1, "L3-M01", "VERIFIED"),
            _route("job-mongo", 2, "L3-M01", "DISPATCHED"),
            _route("job-mongo", 3, "L3-M01", "FAILED_RETRYABLE"),
            _route("job-mongo", 4, "L3-M03", "VERIFIED"),
            _route("job-file", 1, "L3-M02", "VERIFIED"),
        ],
    )
    session.commit()


def test_sync_progress_counts_routes_per_store_for_the_latest_jobs(
    sessions: sessionmaker[Session],
) -> None:
    with sessions() as session:
        _seed(session)
        jobs = SqlCatalogRepository(session).sync_progress(ORG, 20)

    assert [job.job_id for job in jobs] == ["job-mongo", "job-file"]  # most recently updated first
    mongo = jobs[0]
    assert (mongo.scope_key, mongo.state, mongo.phase) == ("scope-mongo", "RUNNING", "WAITING")
    assert mongo.updated_at.tzinfo is not None
    curated, graph = mongo.stores
    assert (curated.store_module, curated.total, curated.verified) == ("L3-M01", 3, 1)
    assert (curated.pending, curated.failed) == (1, 1)
    assert (graph.store_module, graph.total, graph.verified) == ("L3-M03", 1, 1)
    assert [store.store_module for store in jobs[1].stores] == ["L3-M02"]


def test_sync_progress_is_bounded_and_organization_scoped(sessions: sessionmaker[Session]) -> None:
    with sessions() as session:
        _seed(session)
        repository = SqlCatalogRepository(session)
        assert [job.job_id for job in repository.sync_progress(ORG, 1)] == ["job-mongo"]
        assert repository.sync_progress("org-other", 20) == ()


class _Allow:
    def allowed(self, *_args: str) -> bool:
        return True


def test_status_carries_the_sync_jobs(sessions: sessionmaker[Session]) -> None:
    with sessions() as session:
        _seed(session)
        result = ReadStatus(
            SqlCatalogRepository(session),
            _Allow(),
            "AVAILABLE",
            {"L3-M01": "UP"},
        ).execute(
            StatusQueryV1(
                organization_id=ORG,
                correlation_id="c-1",
                principal_id="p-1",
                purpose_code="OPERATIONS_STATUS",
            )
        )
    assert [job.job_id for job in result.jobs] == ["job-mongo", "job-file"]
