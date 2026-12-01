"""L3-M04 serving head (projection versions) and lineage pages that carry their owner nodes."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.queries import ResolveServingHead
from data_platform.layer3_storage.m04_metadata_lineage.domain.routing import (
    artifact_node,
    lineage_edge,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.lineage_nodes import (
    lineage_node_type,
    versioned_node,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    EVIDENCE,
    LINEAGE_EDGES,
    MANIFEST_ENTRIES,
    MANIFESTS,
    SOURCE_REFERENCES,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.repositories import (
    SqlCatalogRepository,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    HeadReadRequestV1,
    HeadReadResultV1,
    StoreProjectionV1,
)

pytestmark = pytest.mark.integration
ORG = "org-a"
NOW = datetime(2026, 11, 23, tzinfo=UTC)


class _Store:
    def __init__(self, module: str, projection: StoreProjectionV1) -> None:
        self.store_module = module
        self.projection = projection
        self.calls = 0

    def current(self, organization_id: str, scope_key: str) -> StoreProjectionV1:
        self.calls += 1
        return self.projection


def _request() -> HeadReadRequestV1:
    return HeadReadRequestV1(
        organization_id=ORG,
        scope_key="scope-a",
        correlation_id="c-1",
        principal_id="p-1",
        purpose_code="ANALYTICS_READ",
    )


def _current() -> HeadReadResultV1:
    return HeadReadResultV1(
        organization_id=ORG,
        scope_key="scope-a",
        status="CURRENT",
        manifest_id="m1",
        manifest_version=1,
        manifest_checksum="a" * 64,
        receipt_id="r1",
        receipt_checksum="b" * 64,
        head_token="head-1",  # noqa: S106 - opaque head token fixture
    )


def test_serving_head_reports_projection_of_each_serving_store_and_skips_graph() -> None:
    curated = _Store("L3-M01", StoreProjectionV1("m1", 1, 3))
    vector = _Store("L3-M02", StoreProjectionV1(None, None, 0))  # never served this scope
    graph = _Store("L3-M03", StoreProjectionV1("m1", 1, 9))
    result = ResolveServingHead(lambda request: _current(), [curated, vector, graph]).execute(
        _request()
    )
    assert result.status == "CURRENT"
    assert result.store_projection_versions == {"L3-M01": 3}
    assert graph.calls == 0  # graph reads bind to the manifest checksum, never a projection


def test_serving_head_is_not_ready_when_a_store_diverges_from_the_head() -> None:
    curated = _Store("L3-M01", StoreProjectionV1("m2", 2, 4))  # ahead after a half-done move
    result = ResolveServingHead(lambda request: _current(), [curated]).execute(_request())
    assert result.status == "NOT_READY"
    assert result.safe_error_code == "STORE_PROJECTION_DIVERGED:L3-M01"
    assert result.manifest_id is None and result.store_projection_versions == {}


def test_serving_head_passes_non_current_results_through_without_store_calls() -> None:
    curated = _Store("L3-M01", StoreProjectionV1("m1", 1, 1))
    missing = HeadReadResultV1(organization_id=ORG, scope_key="scope-a", status="NOT_FOUND")
    result = ResolveServingHead(lambda request: missing, [curated]).execute(_request())
    assert result == missing and curated.calls == 0


def test_serving_head_requires_at_least_one_serving_projection() -> None:
    result = ResolveServingHead(lambda request: _current(), []).execute(_request())
    assert result.status == "NOT_READY" and result.safe_error_code == "NO_SERVING_PROJECTION"


def test_node_ids_map_to_typed_index_columns() -> None:
    assert lineage_node_type("l2-artifact:a@1") == "L2_ARTIFACT"
    assert lineage_node_type("m08-manifest:m@2") == "M08_MANIFEST"
    assert lineage_node_type("unknown:x") is None
    assert versioned_node("l2-artifact:a@b@3", "l2-artifact:") == ("a@b", 3)
    assert versioned_node("l2-artifact:a", "l2-artifact:") is None
    assert versioned_node("l2-artifact:a@0", "l2-artifact:") is None


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _seed(session: Session) -> None:
    session.execute(
        insert(MANIFESTS),
        [
            {
                "organization_id": ORG,
                "scope_key": "scope-a",
                "manifest_id": "m1",
                "manifest_version": 1,
                "manifest_checksum": "1" * 64,
                "root_run_id": "run",
                "generation": 0,
                "lifecycle": "PUBLISHED",
                "completeness": "COMPLETE",
                "quality_report_id": "q",
                "lineage_root": "2" * 64,
                "entry_root": "3" * 64,
                "registered_at": NOW,
            }
        ],
    )
    session.execute(
        insert(MANIFEST_ENTRIES),
        [
            {
                "organization_id": ORG,
                "manifest_id": "m1",
                "manifest_version": 1,
                "group_kind": "NORMALIZED_RECORDS",
                "artifact_id": "art-1",
                "artifact_version": 1,
                "artifact_checksum": "4" * 64,
                "accepted": True,
                "applicable": True,
                "state": "MATERIALIZED",
                "producer_module": "L2-M04",
                "source_reference_ids": ["src-1"],
                "evidence_reference_ids": ["ev-1"],
            }
        ],
    )
    session.execute(
        insert(SOURCE_REFERENCES),
        [
            {
                "organization_id": ORG,
                "source_reference_id": "src-1",
                "reference_version": 1,
                "reference_checksum": "5" * 64,
                "provider": "UNRESOLVED",
                "source_asset_id": "asset-1",
                "availability": {},
                "safe_values": {},
            }
        ],
    )
    session.execute(
        insert(EVIDENCE),
        [
            {
                "organization_id": ORG,
                "evidence_id": "ev-1",
                "evidence_version": 1,
                "evidence_checksum": "6" * 64,
                "evidence_kind": "LAYER2_EVIDENCE",
                "support_role": "PRIMARY",
                "catalog_object_id": None,
                "source_reference_id": "src-1",
                "locator": {},
                "state": "REFERENCED",
                "missing_codes": [],
            }
        ],
    )
    artifact = ("L2_ARTIFACT", artifact_node("art-1", 1))
    edges = (
        lineage_edge(ORG, "GOVERNED_BY_MANIFEST", artifact, ("M08_MANIFEST", "m08-manifest:m1@1"),
                     assertion_class="DECLARED", required=True),
        lineage_edge(ORG, "SOURCED_FROM", artifact, ("SOURCE_REFERENCE", "source:src-1"),
                     assertion_class="DECLARED", required=True),
        lineage_edge(ORG, "SUPPORTED_BY", artifact, ("EVIDENCE", "evidence:ev-1"),
                     assertion_class="DECLARED", required=False),
        lineage_edge(ORG, "MATERIALIZED_FROM",
                     ("L3_OBJECT", "l3:L3-M01:NORMALIZED_RECORDS:art-1@1"),
                     artifact, assertion_class="OBSERVED", required=True),
        # Another artifact's edge must never leak into this anchor's page.
        lineage_edge(ORG, "SOURCED_FROM", ("L2_ARTIFACT", artifact_node("art-2", 1)),
                     ("SOURCE_REFERENCE", "source:src-9"), assertion_class="DECLARED",
                     required=True),
    )  # fmt: skip
    session.execute(
        insert(LINEAGE_EDGES),
        [
            {
                "organization_id": ORG,
                "edge_id": edge.edge_id,
                "edge_version": 1,
                "edge_checksum": edge.checksum,
                "from_type": edge.from_type,
                "from_id": edge.from_id,
                "to_type": edge.to_type,
                "to_id": edge.to_id,
                "edge_kind": edge.kind,
                "assertion_class": edge.assertion_class,
                "required": edge.required,
                "state": edge.state,
                "missing_reason": edge.missing_reason,
            }
            for edge in edges
        ],
    )
    session.commit()


def test_lineage_page_carries_owner_nodes_for_catalogued_endpoints(
    sessions: sessionmaker[Session],
) -> None:
    with sessions() as session:
        _seed(session)
        nodes, edges, cursor = SqlCatalogRepository(session).lineage_page(
            ORG, artifact_node("art-1", 1), "BOTH", 100, None
        )
    assert cursor is None
    assert sorted(edge.kind for edge in edges) == [
        "GOVERNED_BY_MANIFEST",
        "MATERIALIZED_FROM",
        "SOURCED_FROM",
        "SUPPORTED_BY",
    ]
    by_id = {node.public_id: node for node in nodes}
    assert set(by_id) == {
        "evidence:ev-1",
        "l2-artifact:art-1@1",
        "m08-manifest:m1@1",
        "source:src-1",
    }  # the store object is not catalogued: no node
    assert by_id["l2-artifact:art-1@1"].checksum == "4" * 64
    assert by_id["m08-manifest:m1@1"].safe_metadata["scope_key"] == "scope-a"
    assert by_id["source:src-1"].state == "PARTIAL"  # Layer 1 has not resolved the provider
    # A registered (REFERENCED) evidence root is proven; its locator is reported separately.
    assert by_id["evidence:ev-1"].state == "VERIFIED"
    assert by_id["evidence:ev-1"].safe_metadata["pointer_state"] == "REFERENCED"


def test_lineage_page_without_catalogued_endpoints_has_no_nodes(
    sessions: sessionmaker[Session],
) -> None:
    with sessions() as session:
        _seed(session)
        nodes, edges, _ = SqlCatalogRepository(session).lineage_page(
            ORG, "l3:L3-M01:NORMALIZED_RECORDS:art-1@1", "DOWNSTREAM", 100, None
        )
    assert [edge.kind for edge in edges] == ["MATERIALIZED_FROM"]
    assert [node.public_id for node in nodes] == []  # artifact has no governing edge here
