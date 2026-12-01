"""``build_layer3_runtime`` end to end on SQLite twins, driving the real Celery task bodies.

intake → coordinator → outbox → L3-M01 route task → route-result → completed job, with an
in-memory broker; disabled stores register nothing and their routes are never published.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from celery import Celery
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer2_processing.m04_cleaning_normalization.application.queries import (
    ReadCuratedBatchPage,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db import (
    models as curated_models,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    JOBS,
    OUTBOX,
    ROUTES,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    Base as CatalogBase,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.ports.manifest_reader import (
    FeedItem,
    FeedPage,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers import (
    INTAKE_TASK,
    M04_QUEUE,
    SYNC_TASK,
)
from data_platform.layer3_storage.wiring import runtime as layer3_runtime
from data_platform.layer3_storage.wiring.runtime import Layer2Readers, build_layer3_runtime
from data_platform.layer3_storage.wiring.workers.routes import STORE_ROUTE_TASKS
from tests.layer3_storage.m01_curated_store.integration.test_route_materialization import (
    RECORDS,
    ROOT_R,
    ROOT_T,
    TEXT,
    NormalizedPages,
)
from tests.layer3_storage.support.layer2_fixtures import ORG

pytestmark = pytest.mark.integration
H = "a" * 64


class Settings(EnvironmentConfiguration):
    def layer3_catalog_cursor_secret(self) -> SecretStr:
        return SecretStr("s" * 32)


def _settings() -> EnvironmentConfiguration:
    return Settings.model_construct(
        tenant_id=ORG,
        enable_layer3_catalog_runtime=True,
        enable_layer3_curated_runtime=True,
        enable_layer3_graph_runtime=False,
        enable_layer3_vector_runtime=False,
    )


class Reader:
    def __init__(self, *, with_entities: bool = False) -> None:
        self.with_entities = with_entities

    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        entries = [
            ManifestEntry(
                str(RECORDS), 1, "NORMALIZED_RECORDS", ROOT_R, True, True, "L2-M04", ("a-1",)
            ),
            ManifestEntry(str(TEXT), 1, "NORMALIZED_TEXT", ROOT_T, True, True, "L2-M04", ("a-2",)),
        ]
        if self.with_entities:
            entries.append(
                ManifestEntry("ent-1", 1, "ENTITY_RESOLUTION", H, True, True, "L2-M05", ("a-1",))
            )
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1",
            0,
            "PUBLISHED",
            "COMPLETE",
            "quality-1",
            H,
            tuple(entries),
        )


class Broker:
    """Capture ``send_task`` and deliver messages to the registered task bodies in order."""

    def __init__(self, celery: Celery) -> None:
        self.celery = celery
        self.messages: list[tuple[str, list[Any], str | None]] = []
        self.delivered: list[str] = []

    def send_task(self, name: str, args: Any = None, queue: str | None = None, **_: Any) -> None:
        self.messages.append((name, list(args or ()), queue))

    def drain(self, limit: int = 200) -> None:
        for _ in range(limit):
            if not self.messages:
                return
            name, args, _queue = self.messages.pop(0)
            self.delivered.append(name)
            self.celery.tasks[name].run(*args)
        raise AssertionError("broker did not drain")


def _engine(schema: str) -> Engine:
    return create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={schema: None})


@pytest.fixture
def stores() -> Iterator[tuple[sessionmaker[Session], sessionmaker[Session]]]:
    catalog, curated = _engine("layer3_catalog"), _engine("layer3_curated")
    CatalogBase.metadata.create_all(catalog)
    curated_models.Base.metadata.create_all(curated)
    yield (
        sessionmaker(bind=catalog, expire_on_commit=False),
        sessionmaker(bind=curated, expire_on_commit=False),
    )
    catalog.dispose()
    curated.dispose()


class Feed:
    """In-test L2-M08 cursor: one published manifest, matching ``Reader``."""

    def list_published(self, organization_id: str, cursor: str | None, page_size: int) -> Any:
        if cursor is not None:
            return FeedPage((), None)
        return FeedPage((FeedItem("manifest-1", 1, H, "scope-a", "PUBLISHED"),), "0")

    def read_lifecycles(self, organization_id: str, manifest_ids: tuple[str, ...]) -> Any:
        return {manifest_id: (1, "PUBLISHED") for manifest_id in manifest_ids}


def _runtime(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
    reader: Reader,
    *,
    feed: Feed | None = None,
) -> tuple[Any, Broker, sessionmaker[Session]]:
    catalog, curated = stores
    celery = Celery("layer3-test", set_as_current=False)
    celery.conf.beat_schedule = {"layer2-runtime-recovery": {"task": "x", "schedule": 10.0}}
    broker = Broker(celery)
    celery.send_task = broker.send_task  # type: ignore[method-assign]
    runtime = build_layer3_runtime(
        settings=_settings(),
        celery=celery,
        catalog_runtime=CatalogRuntime("AVAILABLE", None, catalog),
        manifest_reader=reader,
        layer2_readers=Layer2Readers(curated_batch=ReadCuratedBatchPage(NormalizedPages())),
        manifest_feed=feed,
        curated_sessions=curated,
    )
    return runtime, broker, catalog


def _intake() -> dict[str, object]:
    return {
        "organization_id": ORG,
        "correlation_id": "corr-1",
        "trigger": "EVENT",
        "manifest_id": "manifest-1",
        "manifest_version": 1,
        "manifest_checksum": H,
    }


def test_runtime_registers_only_composed_stores_and_completes_a_curated_job(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
) -> None:
    runtime, broker, catalog = _runtime(stores, Reader())
    m01 = STORE_ROUTE_TASKS["L3-M01"]
    assert runtime.queues == (M04_QUEUE, m01.queue)
    assert runtime.stores == {
        "L3-M01": "AVAILABLE",
        "L3-M02": "NOT_CONFIGURED",
        "L3-M03": "NOT_CONFIGURED",
    }
    assert runtime.composition.status == "AVAILABLE"
    assert runtime.composition.catalog_status == "AVAILABLE"
    assert m01.task_name in broker.celery.tasks
    assert STORE_ROUTE_TASKS["L3-M03"].task_name not in broker.celery.tasks

    broker.messages.append((INTAKE_TASK, [_intake()], M04_QUEUE))
    broker.drain()
    assert broker.delivered.count(m01.task_name) == 2
    with catalog() as session:
        assert session.execute(select(JOBS.c.state)).scalar_one() == "COMPLETED"
    with stores[1]() as session:
        count = session.execute(
            select(func.count()).select_from(curated_models.CURATED_OBJECTS)
        ).scalar_one()
    assert count == 4  # 2 accepted records + 2 document elements


def test_a_route_for_an_unregistered_store_stays_queued(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # M03 counts as enabled (only deliberately disabled stores are skipped) but is not composed.
    monkeypatch.setattr(layer3_runtime, "disabled_stores", lambda _settings: frozenset())
    _, broker, catalog = _runtime(stores, Reader(with_entities=True))
    broker.messages.append((INTAKE_TASK, [_intake()], M04_QUEUE))
    broker.drain()
    assert STORE_ROUTE_TASKS["L3-M03"].task_name not in broker.delivered
    with catalog() as session:
        states = dict(session.execute(select(ROUTES.c.store_module, ROUTES.c.state)).tuples().all())
        pending = session.execute(
            select(func.count()).select_from(OUTBOX).where(OUTBOX.c.published_at.is_(None))
        ).scalar_one()
        job = session.execute(select(JOBS.c.state)).scalar_one()
    assert states["L3-M03"] == "QUEUED"  # never published into a queue nobody consumes
    assert pending == 1 and job == "RUNNING"


def test_a_deliberately_disabled_store_gets_no_route_and_does_not_block_the_job(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
) -> None:
    _, broker, catalog = _runtime(stores, Reader(with_entities=True))  # graph runtime is off
    broker.messages.append((INTAKE_TASK, [_intake()], M04_QUEUE))
    broker.drain()
    with catalog() as session:
        modules = set(session.execute(select(ROUTES.c.store_module)).scalars())
        job = session.execute(select(JOBS.c.state)).scalar_one()
    assert modules == {"L3-M01"}
    # The job closes on its M01 route alone (this harness has no M05 reader for M01, so
    # that route fails retryably); it never waits on a store that will not run.
    assert job == "FAILED_RETRYABLE"


def test_the_periodic_manifest_sync_drives_the_whole_pipeline(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
) -> None:
    _, broker, catalog = _runtime(stores, Reader(), feed=Feed())
    schedule = broker.celery.conf.beat_schedule
    assert "layer2-runtime-recovery" in schedule  # Layer 2 schedule is merged, not replaced
    assert {schedule[name]["task"] for name in schedule if name.startswith("layer3-")} >= {
        SYNC_TASK,
        "layer3.m04.reconcile.v1",
        "layer3.m04.outbox.v1",
    }
    broker.messages.append((SYNC_TASK, [], M04_QUEUE))  # what beat delivers
    broker.drain()
    assert INTAKE_TASK not in broker.delivered  # the sync registers the manifest itself
    with catalog() as session:
        assert session.execute(select(JOBS.c.state)).scalar_one() == "COMPLETED"
    broker.messages.append((SYNC_TASK, [], M04_QUEUE))
    broker.drain()  # caught up: no second job, nothing re-materialized
    with catalog() as session:
        assert session.execute(select(func.count()).select_from(JOBS)).scalar_one() == 1


def test_a_completed_job_becomes_the_visible_head_and_a_revoke_withdraws_it(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
) -> None:
    from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import HEADS
    from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
        HeadReadRequestV1,
        ManifestLifecycleCommandV1,
    )
    from data_platform.layer3_storage.m04_metadata_lineage.workers import (
        LIFECYCLE_TASK,
        PUBLISH_HEADS_TASK,
    )

    runtime, broker, catalog = _runtime(stores, Reader())
    assert runtime.store_health == {
        "L3-M01": "UP",
        "L3-M02": "NOT_CONFIGURED",
        "L3-M03": "NOT_CONFIGURED",
    }
    broker.messages.append((INTAKE_TASK, [_intake()], M04_QUEUE))
    broker.drain()
    assert PUBLISH_HEADS_TASK in broker.delivered  # the completed job kicked the head publisher
    with catalog() as session:
        head = session.execute(select(HEADS.c.manifest_id, HEADS.c.manifest_version)).one()
    assert tuple(head) == ("manifest-1", 1)
    with stores[1]() as session:
        projection = session.execute(
            select(
                curated_models.CURRENT_PROJECTIONS.c.manifest_id,
                curated_models.CURRENT_PROJECTIONS.c.projection_version,
            )
        ).one()
        states = set(session.execute(select(curated_models.MEMBERSHIPS.c.state)).scalars())
    assert tuple(projection) == ("manifest-1", 1) and states == {"CURRENT"}

    metadata = runtime.composition.metadata_lineage
    head_read = HeadReadRequestV1(
        organization_id=ORG,
        scope_key="scope-a",
        correlation_id="c",
        principal_id="layer4",
        purpose_code="STORE_VISIBILITY",
    )
    assert metadata.resolve_head.execute(head_read).status == "CURRENT"

    lifecycle = ManifestLifecycleCommandV1(
        organization_id=ORG,
        correlation_id="c",
        manifest_id="manifest-1",
        manifest_version=1,
        lifecycle="REVOKED",
    )
    broker.messages.append((LIFECYCLE_TASK, [lifecycle.model_dump(mode="json")], M04_QUEUE))
    broker.drain()
    resolved = metadata.resolve_head.execute(head_read)
    assert (resolved.status, resolved.head_token) == ("REVOKED", None)
    with stores[1]() as session:
        states = set(session.execute(select(curated_models.MEMBERSHIPS.c.state)).scalars())
    assert states == {"REVOKED"}  # nothing of the revoked manifest stays visible
    summary = metadata.publish_heads.execute()
    assert (summary["revoked"], summary["advanced"]) == (0, 0)  # recorded once, then idle
