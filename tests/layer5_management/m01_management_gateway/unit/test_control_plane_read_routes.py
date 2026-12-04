"""Control Plane read routes added for the Layer 5 UI: catalog, lineage, policy, audit, L4."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    LineageReadRequestV1,
    LineageReadResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.lineage import (
    LineageEdgeV1,
    LineageNodeV1,
)
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer4_access.m08_access_policy.infrastructure import FilePolicyCatalog
from data_platform.layer4_access.wiring.runtime import SafeLogAudit
from data_platform.layer5_management.m01_management_gateway import api
from data_platform.layer5_management.m01_management_gateway.catalog.lineage_trace import (
    MAX_CALLS,
    trace_lineage,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    LAYER3_CATALOG_PURPOSE,
    GatewayUnavailable,
    Layer3OperationsFacade,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    LineageTraceRequest,
)
from data_platform.layer5_management.m01_management_gateway.governance.audit_view import (
    AuditExplorerFacade,
)
from data_platform.layer5_management.m01_management_gateway.governance.governance_view import (
    GovernancePolicyFacade,
)
from data_platform.layer5_management.m01_management_gateway.knowledge.knowledge_proxy import (
    KnowledgeGatewayBridge,
    KnowledgeGatewayConfig,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_runtime import (
    _run_timing,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.quality_view import (
    QualityReviewViews,
)

ORG = "thesis-org"
HEADERS = {"X-Organization-ID": ORG, "X-Principal-ID": "operator", "X-Roles": "OPERATOR"}
SHA = "a" * 64
MANIFEST = "m08-manifest:11111111-1111-1111-1111-111111111111@2"
ARTIFACT = "l2-artifact:22222222-2222-2222-2222-222222222222@1"
SOURCE = "source:asset-1"
STORE_OBJECT = "l3:L3-M01:NORMALIZED_TEXT:22222222-2222-2222-2222-222222222222@1"


# -- lineage ---------------------------------------------------------------------------
def _edge(kind: str, from_id: str, to_id: str, **extra: Any) -> LineageEdgeV1:
    return LineageEdgeV1(
        edge_id=f"{kind}:{from_id}->{to_id}",
        kind=kind,  # type: ignore[arg-type]
        from_id=from_id,
        to_id=to_id,
        checksum=SHA,
        state=extra.pop("state", "VERIFIED"),
        required=extra.pop("required", True),
        **extra,
    )


_GRAPH = {
    MANIFEST: [_edge("GOVERNED_BY_MANIFEST", ARTIFACT, MANIFEST)],
    ARTIFACT: [
        _edge("GOVERNED_BY_MANIFEST", ARTIFACT, MANIFEST),
        _edge("SOURCED_FROM", ARTIFACT, SOURCE),
        _edge("MATERIALIZED_FROM", STORE_OBJECT, ARTIFACT),
    ],
    SOURCE: [_edge("SOURCED_FROM", ARTIFACT, SOURCE)],
    STORE_OBJECT: [_edge("MATERIALIZED_FROM", STORE_OBJECT, ARTIFACT)],
}


class _LineageReader:
    def __init__(self) -> None:
        self.requests: list[LineageReadRequestV1] = []

    def execute(self, request: LineageReadRequestV1) -> LineageReadResultV1:
        self.requests.append(request)
        edges = tuple(_GRAPH.get(request.anchor_id, ()))
        nodes = (
            (
                LineageNodeV1(
                    kind="MANIFEST",
                    public_id=MANIFEST,
                    version=2,
                    checksum=SHA,
                    state="VERIFIED",
                    safe_metadata={"scope_key": "run-lineage:x"},
                ),
            )
            if request.anchor_id == MANIFEST
            else ()
        )
        return LineageReadResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            status="OK",
            completeness="COMPLETE",
            nodes=nodes,
            edges=edges,
            missing_links=(),
            next_cursor="next" if request.anchor_id == MANIFEST else None,
        )


def _trace(reader: _LineageReader, **overrides: Any) -> dict[str, Any]:
    request = LineageTraceRequest.model_validate(
        {"anchor_kind": "MANIFEST", "anchor_id": MANIFEST, "direction": "BOTH", **overrides}
    )
    return trace_lineage(
        reader.execute,
        organization_id=ORG,
        principal_id="operator",
        correlation_id="corr",
        purpose_code=LAYER3_CATALOG_PURPOSE,
        request=request,
    )


def test_lineage_trace_expands_hops_and_marks_uncatalogued_nodes() -> None:
    reader = _LineageReader()
    result = _trace(reader, depth=2)

    assert result["status"] == "OK"
    ids = {node["public_id"]: node for node in result["nodes"]}
    assert set(ids) == {MANIFEST, ARTIFACT, SOURCE, STORE_OBJECT}
    assert ids[MANIFEST]["catalogued"] is True
    assert ids[STORE_OBJECT]["catalogued"] is False
    assert ids[STORE_OBJECT]["safe_metadata"] == {
        "store_module": "L3-M01",
        "group_kind": "NORMALIZED_TEXT",
    }
    assert len(result["edges"]) == 3  # deduplicated across hops
    # The anchor's first page continues with a cursor, so the trace reports PARTIAL.
    assert result["next_cursor"] == "next"
    assert result["completeness"] == "PARTIAL"
    assert result["budget"]["hops"] == 2
    assert [item.anchor_id for item in reader.requests] == [MANIFEST, ARTIFACT]
    assert {item.purpose_code for item in reader.requests} == {"OPERATIONS_CATALOG"}


def test_lineage_trace_respects_node_budget_and_unknown_anchor() -> None:
    small = _trace(_LineageReader(), depth=4, max_nodes=2)
    assert len(small["nodes"]) <= 2
    assert small["budget"]["exhausted"] is True
    assert small["budget"]["calls"] <= MAX_CALLS

    missing = _trace(_LineageReader(), anchor_id="l2-artifact:unknown@1", anchor_kind="ARTIFACT")
    assert missing["status"] == "NOT_FOUND"
    assert missing["edges"] == []


def test_lineage_route_requires_layer3_read_role() -> None:
    facade = Layer3OperationsFacade(None, None, lineage_reader=_LineageReader())
    app = FastAPI()
    app.dependency_overrides[api._layer3_service] = lambda: facade
    app.add_exception_handler(GatewayUnavailable, api.gateway_error_response)  # type: ignore[arg-type]
    app.include_router(api.create_management_router())
    client = TestClient(app)
    body = {"anchor_kind": "MANIFEST", "anchor_id": MANIFEST, "depth": 1}

    ok = client.post("/api/management/v1/layer3/lineage", json=body, headers=HEADERS)
    assert ok.status_code == 200
    assert ok.json()["anchor_id"] == MANIFEST

    viewer = {**HEADERS, "X-Roles": "VIEWER"}
    denied = client.post("/api/management/v1/layer3/lineage", json=body, headers=viewer)
    assert denied.status_code == 403
    assert denied.json()["code"] == "MANAGEMENT_FORBIDDEN"

    no_reader = Layer3OperationsFacade(None, None)
    app.dependency_overrides[api._layer3_service] = lambda: no_reader
    unavailable = client.post("/api/management/v1/layer3/lineage", json=body, headers=HEADERS)
    assert unavailable.status_code == 503
    assert unavailable.json()["code"] == "LAYER3_LINEAGE_UNAVAILABLE"


def test_layer3_heads_project_safe_fields_and_contain_failures() -> None:
    class _Heads:
        def execute(self, request: Any) -> Any:
            assert request.purpose_code == "OPERATIONS_CATALOG"
            if request.scope_key == "broken":
                raise RuntimeError("boom")
            return SimpleNamespace(
                model_dump=lambda **kwargs: {"status": "CURRENT", "manifest_version": 2}
            )

    facade = Layer3OperationsFacade(None, None, head_reader=_Heads())
    heads = facade.heads(
        organization_id=ORG, principal_id="op", correlation_id="c", scope_keys=("ok", "broken")
    )
    assert heads["ok"] == {"status": "CURRENT", "manifest_version": 2}
    assert heads["broken"]["status"] == "UNAVAILABLE"


# -- catalog -----------------------------------------------------------------------------
class _CatalogViews(QualityReviewViews):
    def __init__(self) -> None:
        reports = [
            {
                "report_id": "r2",
                "run_id": "run-2",
                "root_run_id": "root-a",
                "gate": "PASS",
                "manifest_id": "m-2",
                "manifest_version": 2,
                "completeness": "COMPLETE",
                "evaluated_at": "2026-11-22T10:00:00+00:00",
                "manifest_stats": {"entries": 10, "omissions": 1},
            },
            {
                "report_id": "r1",
                "run_id": "run-1",
                "root_run_id": "root-a",
                "gate": "REVIEW_REQUIRED",
                "manifest_id": "m-1",
                "manifest_version": 1,
                "completeness": "PARTIAL",
                "evaluated_at": "2026-11-21T10:00:00+00:00",
                "manifest_stats": {"entries": 8, "omissions": 3},
            },
            {"report_id": "r0", "root_run_id": "root-b", "gate": "FAIL", "manifest_id": None},
        ]
        self._quality = SimpleNamespace(
            queries=SimpleNamespace(
                reports=lambda organization_id: reports,
                manifest_states=lambda organization_id, ids: {
                    "m-2": (2, "PUBLISHED"),
                    "m-1": (1, "SUPERSEDED"),
                },
                head=lambda organization_id, scope_key: SimpleNamespace(
                    manifest_id="m-2", revision=2
                ),
            )
        )
        self._workflow = None
        self._dispatch_run = None

    def _lineage_source(self, organization_id: str, root_run_id: str) -> dict[str, Any]:
        return {"source_id": "src", "source_display_name": "Google Drive"}


def test_quality_catalog_groups_versions_by_scope_without_reading_payloads() -> None:
    catalog = _CatalogViews().quality_catalog(ORG)

    assert catalog["totals"] == {
        "scopes": 1,
        "current_manifests": 1,
        "manifest_versions": 2,
        "entries": 10,
        "omissions": 1,
    }
    (scope,) = catalog["items"]
    assert scope["scope_key"] == "run-lineage:root-a"
    assert scope["source_display_name"] == "Google Drive"
    assert [item["version"] for item in scope["versions"]] == [2, 1]
    assert scope["current"]["manifest_id"] == "m-2"
    assert scope["versions"][1]["lifecycle"] == "SUPERSEDED"
    assert scope["head"] == {"manifest_id": "m-2", "revision": 2}


def test_catalog_route_reports_layer3_state() -> None:
    views = _CatalogViews()
    app = FastAPI()
    app.dependency_overrides[api._layer2_service] = lambda: views
    app.add_exception_handler(GatewayUnavailable, api.gateway_error_response)  # type: ignore[arg-type]
    app.include_router(api.create_management_router())
    client = TestClient(app)

    response = client.get("/api/management/v1/catalog/manifests", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["layer3"] == "NOT_CONFIGURED"
    assert response.json()["items"][0]["layer3_head"] is None


# -- governance --------------------------------------------------------------------------
def test_access_policy_projection_reads_the_owner_file() -> None:
    catalog = FilePolicyCatalog.load(Path("src/config/layer4/access-policy.json"))
    facade = GovernancePolicyFacade(
        catalog,
        source_file="src/config/layer4/access-policy.json",
        knowledge_principal_roles=("support_agent",),
        knowledge_organization_id=ORG,
    )
    result = facade.access_policies(ORG, now=datetime(2026, 11, 25, tzinfo=UTC))

    (policy,) = result["items"]
    assert policy["policy_id"] == "thesis-org-knowledge-access"
    assert policy["state"] == "ACTIVE"
    assert policy["checksum"].startswith("sha256:")
    assert {item["obligation_id"] for item in policy["obligations"]} == {
        "mask-email",
        "mask-phone",
    }
    assert result["store_access"]["role_mappings"]["data_steward"]["pii"] is True
    assert result["source"]["file_revision"] == catalog.revision
    assert result["knowledge_principal"]["roles"] == ["support_agent"]
    expired = facade.access_policies(ORG, now=datetime(2028, 1, 1, tzinfo=UTC))
    assert expired["items"][0]["state"] == "EXPIRED"
    # Another organization sees only the knowledge organization's policy, never all.
    assert len(facade.access_policies("other-org")["items"]) == 1


def test_access_policy_route_fails_closed_when_not_loaded() -> None:
    app = FastAPI()
    app.state.governance_policies = GovernancePolicyFacade(None, load_error="missing file")
    app.add_exception_handler(GatewayUnavailable, api.gateway_error_response)  # type: ignore[arg-type]
    app.include_router(api.create_management_router())
    response = TestClient(app).get("/api/management/v1/governance/access-policies", headers=HEADERS)
    assert response.status_code == 503
    assert response.json()["code"] == "L4_M08_POLICY_UNAVAILABLE"


# -- audit -------------------------------------------------------------------------------
class _Gateway:
    def __init__(self, items: list[dict[str, Any]]) -> None:
        self.items = items
        self.calls: list[dict[str, Any]] = []

    def audit_events(self, organization_id: str, **filters: Any) -> list[dict[str, Any]]:
        self.calls.append(filters)
        return self.items


def _l1(minutes: int, correlation: str) -> dict[str, Any]:
    stamp = datetime(2026, 11, 24, 10, 0, tzinfo=UTC) + timedelta(minutes=minutes)
    return {
        "audit_id": str(UUID(int=minutes + 1)),
        "layer": "L1",
        "timestamp": stamp.isoformat(),
        "action": "MANIFEST_PUBLISHED",
        "correlation_id": correlation,
        "resource": "src",
    }


def test_audit_explorer_merges_layers_newest_first_and_pages() -> None:
    gateway = _Gateway([_l1(0, "c-1"), _l1(30, "c-2")])
    ring = SafeLogAudit()
    ring._recent.append(
        {
            "event_id": str(uuid4()),
            "organization_id": ORG,
            "correlation_id": "c-1",
            "principal_id": "operator",
            "outcome": "ANSWERED",
            "occurred_at": "2026-11-24T10:20:00+00:00",
            "snapshot_refs": [{"scope_key": "run-lineage:x"}],
        }
    )
    explorer = AuditExplorerFacade(
        gateway,  # type: ignore[arg-type]
        layer2_events=lambda org: {
            "m05": None,
            "m08": [
                {
                    "decision_id": "d-1",
                    "artifact_id": "art",
                    "action": "APPROVE",
                    "actor_id": "reviewer",
                    "decided_at": "2026-11-24T10:10:00+00:00",
                }
            ],
        },
        layer4_audit=ring,
    )

    first = explorer.events(ORG, limit=2)
    assert [item["layer"] for item in first["items"]] == ["L1", "L4"]
    assert first["sources"] == {
        "L3": "NOT_EXPOSED",
        "L1": "CONNECTED",
        "L2": "PARTIAL",
        "L4": "IN_PROCESS_RING",
    }
    second = explorer.events(ORG, limit=2, cursor=first["next_cursor"])
    assert [item.get("module") for item in second["items"]] == ["L2-M08", None]
    assert second["next_cursor"] is None

    traced = explorer.events(ORG, correlation_id="c-1")
    assert {item["layer"] for item in traced["items"]} == {"L1", "L4"}
    assert gateway.calls[-1]["correlation_id"] == "c-1"

    with pytest.raises(GatewayUnavailable):
        explorer.events(ORG, cursor="garbage")


def test_audit_route_filters_layers_and_fails_closed_without_sources() -> None:
    ring = SafeLogAudit()
    app = FastAPI()
    app.state.management_gateway = None
    app.state.layer4_audit = ring
    app.add_exception_handler(GatewayUnavailable, api.gateway_error_response)  # type: ignore[arg-type]
    app.include_router(api.create_management_router())
    client = TestClient(app)
    response = client.get("/api/management/v1/audit?layer=L1,L4", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["sources"]["L1"] == "NOT_CONFIGURED"
    assert response.json()["sources"]["L4"] == "IN_PROCESS_RING"
    assert "L2" not in response.json()["sources"]
    assert client.get("/api/management/v1/audit?layer=L9", headers=HEADERS).status_code == 422
    only_l1 = client.get("/api/management/v1/audit?layer=L1", headers=HEADERS)
    assert only_l1.status_code == 503
    assert only_l1.json()["code"] == "MANAGEMENT_DEPENDENCY_UNAVAILABLE"


def test_layer4_audit_ring_is_bounded_and_tenant_scoped() -> None:
    ring = SafeLogAudit(capacity=2)
    for index in range(3):
        ring._recent.append({"organization_id": ORG, "event_id": index})
    ring._recent.append({"organization_id": "other", "event_id": 9})
    assert [item["event_id"] for item in ring.recent(ORG)] == [2]


# -- knowledge bridge ----------------------------------------------------------------------
class _Execute:
    def __init__(self) -> None:
        self.credential: Any = None

    async def execute(self, body: KnowledgeQueryV1, credential: Any) -> Any:
        self.credential = credential
        return SimpleNamespace(model_dump=lambda **kwargs: {"status": "ANSWERED"})


def _query() -> dict[str, Any]:
    return {
        "request_id": str(uuid4()),
        "organization_id": ORG,
        "purpose": "CUSTOMER_SUPPORT",
        "query_mode": "AUTO",
        "text_query": "Khach QH-CUST-003399",
        "scope_keys": ["run-lineage:x"],
        "snapshot_selector": {"mode": "CURRENT"},
        "top_k": 5,
        "page_size": 10,
        "deadline": (datetime.now(UTC) + timedelta(seconds=30)).isoformat(),
    }


def test_knowledge_bridge_uses_server_principal_not_browser_roles() -> None:
    execute = _Execute()
    capabilities = SimpleNamespace(
        execute=lambda now: SimpleNamespace(model_dump=lambda **kwargs: {"capabilities": []})
    )
    bridge = KnowledgeGatewayBridge(
        SimpleNamespace(execute=execute, capabilities=capabilities),
        KnowledgeGatewayConfig(ORG, ("support_agent",), enabled=True),
        SimpleNamespace(now=lambda: datetime.now(UTC)),
    )
    app = FastAPI()
    app.state.knowledge_gateway = bridge
    app.add_exception_handler(GatewayUnavailable, api.gateway_error_response)  # type: ignore[arg-type]
    app.include_router(api.create_management_router())
    client = TestClient(app)

    steward = {**HEADERS, "X-Roles": "DATA_STEWARD"}
    response = client.post("/api/management/v1/knowledge/query", json=_query(), headers=steward)
    assert response.status_code == 200
    assert response.json() == {"status": "ANSWERED"}
    principal = execute.credential.verified_principal
    assert principal.principal_id == "operator"
    assert principal.roles == ("support_agent",)  # never the browser's DATA_STEWARD

    caps = client.get("/api/management/v1/knowledge/capabilities", headers=HEADERS)
    assert caps.json()["runtime_enabled"] is True
    viewer = {**HEADERS, "X-Roles": "VIEWER"}
    assert (
        client.post("/api/management/v1/knowledge/query", json=_query(), headers=viewer).status_code
        == 403
    )


def test_knowledge_bridge_reports_disabled_runtime() -> None:
    bridge = KnowledgeGatewayBridge(
        SimpleNamespace(execute=None), KnowledgeGatewayConfig(ORG, ()), SimpleNamespace()
    )
    with pytest.raises(GatewayUnavailable) as error:
        asyncio.run(bridge.query(KnowledgeQueryV1.model_validate(_query()), "operator"))
    assert error.value.code == "L4_RUNTIME_DISABLED"


# -- run timing --------------------------------------------------------------------------
def test_run_timing_uses_row_columns_and_never_guesses() -> None:
    run = SimpleNamespace(run_id=UUID(int=7), state="SUCCEEDED")
    start = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)
    store = SimpleNamespace(
        run_timestamps=lambda org, ids: {UUID(int=7): (start, start + timedelta(seconds=90))}
    )
    assert _run_timing(store, ORG, run)["duration_seconds"] == 90.0
    running = SimpleNamespace(run_id=UUID(int=7), state="RUNNING")
    assert _run_timing(store, ORG, running)["finished_at"] is None
    assert _run_timing(SimpleNamespace(), ORG, run) == {
        "started_at": None,
        "updated_at": None,
        "finished_at": None,
        "duration_seconds": None,
    }
