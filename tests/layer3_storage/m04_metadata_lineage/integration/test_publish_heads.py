"""L3-M04 head publication: head ⇒ visible in every verifying store; stores never regress.

SQLite twin of ``layer3_catalog``; jobs are completed through the real coordinator and route
results; stores are scripted stand-ins of the public ``StoreVisibilityV1`` surface.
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
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import HEADS, Base
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    HeadReadRequestV1,
    ManifestIntakeRequestV1,
    ManifestLifecycleCommandV1,
    MaterializationRouteV1,
    RouteResultV1,
    StoreProjectionV1,
    StoreVisibilityOutcomeV1,
    StoreVisibilityRequestV1,
)

pytestmark = pytest.mark.integration
ORG = "org-a"


def _checksum(version: int) -> str:
    return f"{version:064x}"


class Reader:
    lifecycle = "PUBLISHED"

    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1", 0, "PUBLISHED", "COMPLETE", "quality-1", "b" * 64,
            (
                ManifestEntry(f"text-{version}", 1, "NORMALIZED_TEXT", "c" * 64, True, True,
                              "L2-M04", ("asset-1",)),
                ManifestEntry(f"ent-{version}", 1, "ENTITY_RESOLUTION", "d" * 64, True, True,
                              "L2-M05", ("asset-1",)),
            ),
        )  # fmt: skip


class Store:
    """A monotonic CAS projection, like every real store."""

    def __init__(self, store_module: str) -> None:
        self.store_module = store_module
        self.projection = StoreProjectionV1(None, None, 0)
        self.fail_next: str | None = None
        self.applied: list[tuple[str, int]] = []
        self.commands: dict[str, str] = {}

    def current(self, organization_id: str, scope_key: str) -> StoreProjectionV1:
        return self.projection

    def apply(self, request: StoreVisibilityRequestV1) -> StoreVisibilityOutcomeV1:
        if self.fail_next is not None:
            code, self.fail_next = self.fail_next, None
            return StoreVisibilityOutcomeV1("FAILED", self.projection.projection_version,
                                            retryable=True, safe_error_code=code)  # fmt: skip
        if request.command_id in self.commands:
            return StoreVisibilityOutcomeV1("UNCHANGED", self.projection.projection_version)
        if (request.expected_projection_version, request.expected_previous_manifest_version) != (
            self.projection.projection_version,
            self.projection.manifest_version,
        ):
            return StoreVisibilityOutcomeV1("FAILED", self.projection.projection_version,
                                            safe_error_code="STALE")  # fmt: skip
        if (self.projection.manifest_version or 0) > request.manifest_version:
            return StoreVisibilityOutcomeV1("FAILED", self.projection.projection_version,
                                            safe_error_code="REGRESSION")  # fmt: skip
        self.commands[request.command_id] = request.command_checksum
        self.projection = StoreProjectionV1(
            request.manifest_id, request.manifest_version, self.projection.projection_version + 1
        )
        self.applied.append((request.action, request.manifest_version))
        return StoreVisibilityOutcomeV1("APPLIED", self.projection.projection_version)


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _compose(
    sessions: sessionmaker[Session], stores: list[Any]
) -> tuple[MetadataLineageComposition, list[Mapping[str, Any]]]:
    published: list[Mapping[str, Any]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, sessions),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event, payload: published.append(payload),
        store_visibility=stores,
        settings=CoordinationSettings(),
    )
    return composition, published


def _complete(composition: MetadataLineageComposition, published: list[Any], version: int) -> None:
    assert composition.register_manifest and composition.coordinate
    assert composition.publish_outbox and composition.record_route_result
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG,
            correlation_id="c",
            trigger="EVENT",
            manifest_id=f"m{version}",
            manifest_version=version,
            manifest_checksum=_checksum(version),
        )
    )
    for _ in range(20):
        if composition.coordinate.execute("w").status == "IDLE":
            break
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
                state="VERIFIED",
                item_count=1,
                item_root="e" * 64,
            )
        )


def _head(sessions: sessionmaker[Session]) -> int | None:
    with sessions() as session:
        return session.execute(select(HEADS.c.manifest_version)).scalar_one_or_none()


def test_head_moves_only_after_every_verifying_store_shows_the_manifest(
    sessions: sessionmaker[Session],
) -> None:
    curated, graph, vector = Store("L3-M01"), Store("L3-M03"), Store("L3-M02")
    stores: list[Any] = [curated]
    composition, published = _compose(sessions, stores)
    assert composition.publish_heads is not None
    _complete(composition, published, 1)

    # The receipt says M01 and M03 verified; M03 is not composed in this process yet.
    first = composition.publish_heads.execute()
    assert first["deferred"] == 1 and "STORE_NOT_COMPOSED:L3-M03" in first["errors"][0]
    assert _head(sessions) is None and curated.applied == []

    stores.append(graph)  # the runtime registers stores into the live sequence
    graph.fail_next = "L3-M03-GRAPH-UNAVAILABLE"
    second = composition.publish_heads.execute()
    assert second["deferred"] == 1 and _head(sessions) is None
    assert curated.applied == [("ACTIVATE", 1)]  # a store may lead the head, never trail it

    third = composition.publish_heads.execute()  # M01 is already there: not re-applied
    assert third["advanced"] == 1 and _head(sessions) == 1
    assert curated.applied == [("ACTIVATE", 1)] and graph.applied == [("ACTIVATE", 1)]
    assert vector.applied == []  # not a verifying store of this receipt
    assert composition.publish_heads.execute()["candidates"] == 0


def test_newest_completed_manifest_wins_and_revoke_withdraws_it(
    sessions: sessionmaker[Session],
) -> None:
    curated, graph = Store("L3-M01"), Store("L3-M03")
    composition, published = _compose(sessions, [curated, graph])
    assert composition.publish_heads and composition.apply_lifecycle
    assert composition.resolve_head is not None
    _complete(composition, published, 1)
    _complete(composition, published, 2)
    assert composition.publish_heads.execute()["advanced"] == 1
    assert _head(sessions) == 2 and curated.applied == [("ACTIVATE", 2)]  # v1 is skipped

    composition.apply_lifecycle.execute(
        ManifestLifecycleCommandV1(
            organization_id=ORG,
            correlation_id="c",
            manifest_id="m2",
            manifest_version=2,
            lifecycle="REVOKED",
        )
    )
    summary = composition.publish_heads.execute()
    assert summary["revoked"] == 1
    assert curated.applied[-1] == ("REVOKE", 2) and graph.applied[-1] == ("REVOKE", 2)
    read = HeadReadRequestV1(
        organization_id=ORG,
        scope_key="scope-a",
        correlation_id="c",
        principal_id="p",
        purpose_code="STORE_VISIBILITY",
    )
    assert composition.resolve_head.execute(read).status == "REVOKED"
    # v1 is older than the revoked head: it never resurfaces as current on its own.
    assert composition.publish_heads.execute() == {
        "candidates": 0,
        "advanced": 0,
        "deferred": 0,
        "revoked": 0,
        "healed": 0,  # a revoked head is never re-activated
        "errors": [],
    }
    _complete(composition, published, 3)  # a newer manifest replaces the revoked head
    assert composition.publish_heads.execute()["advanced"] == 1
    assert _head(sessions) == 3
    assert composition.resolve_head.execute(read).status == "CURRENT"


@pytest.mark.tc("TC-L3-010")
def test_a_store_that_lost_its_projection_is_reactivated_at_the_unchanged_head(
    sessions: sessionmaker[Session],
) -> None:
    curated, graph = Store("L3-M01"), Store("L3-M03")
    composition, published = _compose(sessions, [curated, graph])
    assert composition.publish_heads
    _complete(composition, published, 1)
    assert composition.publish_heads.execute()["advanced"] == 1
    assert graph.applied == [("ACTIVATE", 1)]
    # Healthy stores are left alone on later runs.
    assert composition.publish_heads.execute()["healed"] == 0
    # The graph is restored from an empty volume: its projection is gone.
    graph.projection, graph.commands = StoreProjectionV1(None, None, 0), {}
    summary = composition.publish_heads.execute()
    assert summary["healed"] == 1 and summary["errors"] == []
    assert graph.projection.manifest_version == 1 and _head(sessions) == 1
    assert curated.applied == [("ACTIVATE", 1)]  # the intact store was not touched
    # A store ahead of the head (a lost head CAS) is never pulled back.
    graph.projection = StoreProjectionV1("m9", 9, graph.projection.projection_version + 1)
    assert composition.publish_heads.execute()["healed"] == 0
