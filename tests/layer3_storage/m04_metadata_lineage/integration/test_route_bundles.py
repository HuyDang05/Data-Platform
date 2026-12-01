"""L3-M04 route bundles: dispatch, relay and bulk result recording keep per-route accounting."""

from collections.abc import Iterator, Mapping
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    ROUTE_BUNDLE_EVENT,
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
    ROUTES,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    ManifestIntakeRequestV1,
    MaterializationRouteV1,
    RouteResultV1,
)

pytestmark = pytest.mark.integration
ORG = "org-a"
CHECKSUM = "f" * 64


class Reader:
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        semantic = tuple(
            ManifestEntry(f"fact-{i}", 1, "SEMANTIC_ARTIFACTS", f"{i:x}".rjust(64, "c"), True,
                          True, "L2-M06", (f"asset-{i}",))
            for i in range(5)
        )  # fmt: skip
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1", 0, "PUBLISHED", "COMPLETE", "quality-1", "b" * 64,
            (ManifestEntry("text-1", 1, "NORMALIZED_TEXT", "d" * 64, True, True, "L2-M04",
                           ("asset-1",)), *semantic),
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
    sessions: sessionmaker[Session],
) -> tuple[MetadataLineageComposition, list[tuple[str, Mapping[str, Any]]]]:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: published.append((event, payload)),
        settings=CoordinationSettings(bundle_size=2, disabled_stores=frozenset({"L3-M02"})),
    )
    assert composition.register_manifest and composition.coordinate
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG, correlation_id="c", trigger="EVENT", manifest_id="m1",
            manifest_version=1, manifest_checksum=CHECKSUM,
        )
    )  # fmt: skip
    for _ in range(20):
        if composition.coordinate.execute("w").status == "IDLE":
            break
    return composition, published


def _states(sessions: sessionmaker[Session]) -> dict[str, str]:
    with sessions() as session:
        rows = session.execute(select(ROUTES.c.group_kind, ROUTES.c.state)).all()
    return {f"{group}:{i}": state for i, (group, state) in enumerate(sorted(rows))}


def _verified(route: MaterializationRouteV1, attempt: int | None = None) -> RouteResultV1:
    return RouteResultV1(
        organization_id=ORG, route_id=route.route_id, store_module=route.target_module,
        attempt=route.attempt if attempt is None else attempt, state="VERIFIED",
        item_count=1, item_root="e" * 64,
    )  # fmt: skip


def test_semantic_routes_travel_in_bundles_and_complete_the_job_in_bulk(
    sessions: sessionmaker[Session],
) -> None:
    composition, published = _compose(sessions)
    assert composition.publish_outbox and composition.record_route_results
    relay = composition.publish_outbox.execute()
    bundles = [payload for event, payload in published if event == ROUTE_BUNDLE_EVENT]
    singles = [payload for event, payload in published if event != ROUTE_BUNDLE_EVENT]
    assert sorted(len(b["routes"]) for b in bundles) == [1, 2, 2]  # 5 facts, bundles of 2
    assert len(singles) == 1 and relay["published"] == 4  # outbox rows, not routes
    assert set(_states(sessions).values()) == {"DISPATCHED"}  # every bundled route too
    routes = [MaterializationRouteV1.model_validate(r) for b in bundles for r in b["routes"]]
    routes += [MaterializationRouteV1.model_validate(p) for p in singles]
    first = composition.record_route_results.execute(
        [_verified(routes[0]), _verified(routes[1], attempt=routes[1].attempt + 1)]
    )
    assert first["counts"] == {"ACCEPTED": 1, "STALE": 1}  # a wrong attempt never lands
    done = composition.record_route_results.execute([_verified(route) for route in routes])
    assert done["counts"] == {"UNCHANGED": 1, "ACCEPTED": 5}
    assert set(done["phases"].values()) == {"DONE"}
    with sessions() as session:
        assert session.execute(select(JOBS.c.state)).scalar_one() == "COMPLETED"


def test_bundling_can_be_turned_off(sessions: sessionmaker[Session]) -> None:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: published.append((event, payload)),
        settings=CoordinationSettings(bundle_size=1),
    )
    assert composition.register_manifest and composition.coordinate and composition.publish_outbox
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG, correlation_id="c", trigger="EVENT", manifest_id="m1",
            manifest_version=1, manifest_checksum=CHECKSUM,
        )
    )  # fmt: skip
    for _ in range(20):
        if composition.coordinate.execute("w").status == "IDLE":
            break
    composition.publish_outbox.execute()
    assert {event for event, _ in published} == {"layer3.m04.route-dispatch.v1"}


def test_unrouted_claims_get_no_route_and_do_not_block_completion(
    sessions: sessionmaker[Session],
) -> None:
    def unrouted(job: Any, entries: Any) -> frozenset[Any]:
        return frozenset(e.key for e in entries if e.artifact_id in {"fact-0", "fact-1"})

    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: published.append((event, payload)),
        settings=CoordinationSettings(),
        unrouted_entries=unrouted,
    )
    assert composition.register_manifest and composition.coordinate
    assert composition.publish_outbox and composition.record_route_results
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG, correlation_id="c", trigger="EVENT", manifest_id="m1",
            manifest_version=1, manifest_checksum=CHECKSUM,
        )
    )  # fmt: skip
    for _ in range(20):
        if composition.coordinate.execute("w").status == "IDLE":
            break
    with sessions() as session:
        routed = set(session.execute(select(ROUTES.c.artifact_id)).scalars())
    assert routed == {"text-1", "fact-2", "fact-3", "fact-4"}
    composition.publish_outbox.execute()
    routes = [
        MaterializationRouteV1.model_validate(item)
        for _, payload in published
        for item in payload.get("routes", [payload])
    ]
    done = composition.record_route_results.execute([_verified(route) for route in routes])
    assert set(done["phases"].values()) == {"DONE"}


def test_a_failing_planning_filter_never_blocks_planning(sessions: sessionmaker[Session]) -> None:
    def broken(job: Any, entries: Any) -> frozenset[Any]:
        raise RuntimeError("L2-M06 unavailable")

    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: None,
        settings=CoordinationSettings(),
        unrouted_entries=broken,
    )
    assert composition.register_manifest and composition.coordinate
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG, correlation_id="c", trigger="EVENT", manifest_id="m1",
            manifest_version=1, manifest_checksum=CHECKSUM,
        )
    )  # fmt: skip
    for _ in range(20):
        if composition.coordinate.execute("w").status == "IDLE":
            break
    with sessions() as session:
        assert session.execute(select(func.count()).select_from(ROUTES)).scalar_one() == 6


def test_the_runtime_filter_unroutes_only_m05_relation_projections() -> None:
    from types import SimpleNamespace

    from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.artifacts import (
        RelationshipClaimV1,
    )
    from data_platform.layer3_storage.wiring.runtime import m05_projection_claims

    projection = RelationshipClaimV1.model_construct(
        upstream_relation=SimpleNamespace(owner="L2-M05")
    )
    derived = RelationshipClaimV1.model_construct(upstream_relation=None)

    class Lookup:
        def lookup_artifacts(self, org: str, requests: Any) -> dict[str, Any]:
            return {
                "fact-0": SimpleNamespace(artifact=projection),
                "fact-1": SimpleNamespace(artifact=derived),  # e.g. a policy reference: kept
                "fact-2": "semantic artifact not found",
            }

    entries = Reader().read_exact(ORG, "m1", 1, CHECKSUM).entries
    records = [
        SimpleNamespace(
            group_kind=e.group_kind, artifact_id=e.artifact_id, artifact_checksum=e.checksum,
            key=(e.group_kind, e.artifact_id, e.version),
        )
        for e in entries
    ]  # fmt: skip
    unrouted = m05_projection_claims(Lookup())
    assert unrouted is not None
    job = SimpleNamespace(organization_id=ORG)
    assert unrouted(job, tuple(records)) == {("SEMANTIC_ARTIFACTS", "fact-0", 1)}
    assert m05_projection_claims(None) is None
