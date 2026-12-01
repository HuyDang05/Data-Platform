"""M04 holds EMBEDDING_SETS routes until the job's CHUNK_SETS routes are terminal (SQLite twin).

M02 embedding rows bind to chunk rows that M02 must already hold, so dispatching both groups in
parallel would fail embeddings with a reference gap whenever they overtake their chunks.
"""

from collections.abc import Iterator, Mapping
from typing import Any

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    CoordinationSettings,
)
from data_platform.layer3_storage.m04_metadata_lineage.composition import compose_metadata_lineage
from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.routing import (
    RouteRecord,
    RouteState,
    has_releasable_routes,
    held_groups,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.audit import (
    AllowlistedPurposeAuthorizer,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import JOBS, Base
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    ManifestIntakeRequestV1,
    MaterializationRouteV1,
    RouteResultV1,
)

pytestmark = pytest.mark.integration
H = "a" * 64


class Reader:
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1",
            0,
            "PUBLISHED",
            "COMPLETE",
            "quality-1",
            H,
            (
                ManifestEntry("chunks-1", 1, "CHUNK_SETS", H, True, True, "L2-M07", ("a-1",)),
                ManifestEntry("chunks-2", 1, "CHUNK_SETS", H, True, True, "L2-M07", ("a-2",)),
                ManifestEntry("emb-1", 1, "EMBEDDING_SETS", H, True, True, "L2-M07"),
            ),
        )


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _verified(route: MaterializationRouteV1) -> RouteResultV1:
    return RouteResultV1(
        organization_id=route.organization_id,
        route_id=route.route_id,
        store_module=route.target_module,
        attempt=route.attempt,
        state="VERIFIED",
        item_count=1,
        item_root="c" * 64,
    )


def test_embeddings_wait_for_chunks_then_the_job_completes(
    sessions: sessionmaker[Session],
) -> None:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: published.append((event, payload)),
        settings=CoordinationSettings(),
    )
    assert composition.register_manifest and composition.coordinate
    assert composition.publish_outbox and composition.record_route_result
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id="org-a",
            correlation_id="corr-1",
            trigger="EVENT",
            manifest_id="manifest-1",
            manifest_version=1,
            manifest_checksum=H,
        )
    )

    def drain() -> list[MaterializationRouteV1]:
        for _ in range(20):
            if composition.coordinate.execute("worker-a").status == "IDLE":  # type: ignore[union-attr]
                break
        published.clear()
        composition.publish_outbox.execute()  # type: ignore[union-attr]
        return [MaterializationRouteV1.model_validate(payload) for _, payload in published]

    first = drain()
    assert sorted(route.group_kind for route in first) == ["CHUNK_SETS", "CHUNK_SETS"]
    ack = composition.record_route_result.execute(_verified(first[0]))
    assert ack.job_phase == "WAITING"  # one chunk route is still pending
    ack = composition.record_route_result.execute(_verified(first[1]))
    assert ack.job_phase == "DISPATCHING"  # the held embedding route is released

    second = drain()
    assert [route.group_kind for route in second] == ["EMBEDDING_SETS"]
    ack = composition.record_route_result.execute(_verified(second[0]))
    assert ack.job_phase == "DONE"
    with sessions() as session:
        assert session.execute(select(JOBS.c.state)).scalar_one() == "COMPLETED"


def _route(group: str, state: RouteState) -> RouteRecord:
    return RouteRecord(f"{group}-{state}", "job", "L3-M02", group, "L2-M07", "a", 1, H, state, 0)


def test_prerequisite_rules() -> None:
    assert held_groups({"CHUNK_SETS"}) == {"EMBEDDING_SETS"}
    assert held_groups({"EMBEDDING_SETS", "NORMALIZED_TEXT"}) == frozenset()
    held = (
        _route("CHUNK_SETS", RouteState.DISPATCHED),
        _route("EMBEDDING_SETS", RouteState.PLANNED),
    )
    assert not has_releasable_routes(held)
    # A failed prerequisite releases the dependants: the job must still reach a terminal state.
    failed = (
        _route("CHUNK_SETS", RouteState.FAILED_INTEGRITY),
        _route("EMBEDDING_SETS", RouteState.PLANNED),
    )
    assert has_releasable_routes(failed)
