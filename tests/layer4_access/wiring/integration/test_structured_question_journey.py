"""Full governed journey through L4-M01 with the real M02-M08 wiring over scripted L3 ports."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.head import (
    HeadReadRequestV1,
    HeadReadResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.lineage import (
    LineageEdgeV1,
    LineageNodeV1,
    LineageReadRequestV1,
    LineageReadResultV1,
)
from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    SnapshotUnavailable,
)
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer4_access.wiring import build_layer4_dependencies

pytestmark = pytest.mark.integration
ORG = "thesis-org"
POLICY_FILE = Path("src/config/layer4/access-policy.json")
# A scope the repository policy grants right now (sync_layer4_policy_scopes.py rewrites them).
SCOPE = json.loads(POLICY_FILE.read_text(encoding="utf-8"))["organizations"][0]["grants"]["scopes"][
    0
]
ENTITY = "ent_d96ceaaa6b33fb070ad743990dde1640"
MANIFEST, MANIFEST_SHA, RECEIPT_SHA = "manifest-1", "1" * 64, "2" * 64
ARTIFACT, ARTIFACT_SHA = "artifact-1", "3" * 64


def _item(body: dict[str, Any]) -> dict[str, Any]:
    return {
        "body": {
            "item_version": 1,
            "item_checksum": "4" * 64,
            "classification": {"level": "INTERNAL", "binding_ref": "cls"},
            "evidence_reference_ids": ["ev-1"],
            "source_reference_ids": ["src-1"],
            **body,
        },
        "membership": {
            "scope_key": SCOPE,
            "manifest_id": MANIFEST,
            "manifest_version": 1,
            "manifest_checksum": MANIFEST_SHA,
            "state": "CURRENT",
        },
        "artifact_id": ARTIFACT,
        "artifact_version": 1,
        "artifact_checksum": ARTIFACT_SHA,
    }


ENTITY_ITEM = _item(
    {
        "item_type": "CANONICAL_ENTITY",
        "row_key": f"{ARTIFACT}:entity:1",
        "entity_id": ENTITY,
        "entity_type": "CUSTOMER",
        "entity_version": 1,
        "snapshot_checksum": "5" * 64,
        "attributes": {},
    }
)
FACT_ITEM = _item(
    {
        "item_type": "SEMANTIC_FACT",
        "row_key": f"{ARTIFACT}:fact",
        "fact_id": "fact-1",
        "fact_key": "customer.order_count",
        "value": 2,
        "subject_ids": [ENTITY],
        "processors": ["RULE"],
        "confidence_bp": 10000,
        "acceptance_basis": "MACHINE",
    }
)


RECORD_ITEM = _item(
    {
        "item_type": "CURATED_RECORD",
        "row_key": f"{ARTIFACT}:record-1",
        "collection": "customers",
        "source_record_reference": "record-1",
        "fields": {
            "/customer_code": {
                "state": "VALID",
                "value": {"kind": "TEXT", "value": "QH-CUST-001139"},
                "classification": {"level": "INTERNAL", "binding_ref": "cls"},
                "evidence_reference_ids": ["ev-1"],
                "field_checksum": "8" * 64,
            },
            "/email": {
                "state": "VALID",
                "value": {"kind": "EMAIL", "value": "kh001139@quanghuy.test"},
                "classification": {"level": "CONFIDENTIAL", "binding_ref": "cls"},
                "evidence_reference_ids": ["ev-1"],
                "field_checksum": "9" * 64,
            },
        },
    }
)
#: query kind -> the item kind the fake store answers with.
_ITEMS = {
    "GET_ENTITY": ENTITY_ITEM,
    "LIST_FACTS": FACT_ITEM,
    "LIST_ENTITY_RECORDS": RECORD_ITEM,
}


class Curated:
    def __init__(self) -> None:
        self.requests: list[CuratedReadRequestV1] = []

    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        self.requests.append(request)
        known = request.query.model_dump().get("entity_id") == ENTITY or (
            request.query.model_dump().get("subject_id") == ENTITY
        )
        item = _ITEMS[request.query.query_kind]
        return CuratedReadResponseV1.model_validate(
            {
                "organization_id": ORG,
                "correlation_id": request.correlation_id,
                "status": "OK",
                "items": [item] if known else [],
            }
        )


class Heads:
    def __init__(self) -> None:
        self.moved = False

    def execute(self, request: HeadReadRequestV1) -> HeadReadResultV1:
        if request.expected_head_token is not None and self.moved:
            return HeadReadResultV1(
                organization_id=ORG,
                scope_key=request.scope_key,
                status="NOT_READY",
                safe_error_code="HEAD_TOKEN_MISMATCH",
            )
        return HeadReadResultV1(
            organization_id=ORG,
            scope_key=request.scope_key,
            status="CURRENT",
            manifest_id=MANIFEST,
            manifest_version=1,
            manifest_checksum=MANIFEST_SHA,
            receipt_id="receipt-1",
            receipt_checksum=RECEIPT_SHA,
            head_token="head-1",  # noqa: S106 - opaque head token fixture
            store_projection_versions={"L3-M01": 1},
        )


class Lineage:
    def execute(self, request: LineageReadRequestV1) -> LineageReadResultV1:
        anchor = request.anchor_id
        manifest = f"m08-manifest:{MANIFEST}@1"

        def edge(kind: str, source: str, target: str) -> LineageEdgeV1:
            return LineageEdgeV1(
                edge_id=f"{kind}:{target}",
                kind=kind,
                from_id=source,
                to_id=target,
                checksum="9" * 64,
                state="VERIFIED",
                required=True,
            )

        return LineageReadResultV1(
            organization_id=ORG,
            correlation_id=request.correlation_id,
            status="OK",
            completeness="COMPLETE",
            nodes=(
                LineageNodeV1(
                    kind="ARTIFACT", public_id=anchor, version=1, checksum=ARTIFACT_SHA,
                    state="VERIFIED",
                ),
                LineageNodeV1(
                    kind="MANIFEST", public_id=manifest, version=1, checksum=MANIFEST_SHA,
                    state="VERIFIED",
                ),
                LineageNodeV1(
                    kind="EVIDENCE", public_id="evidence:ev-1", version=1, checksum="6" * 64,
                    state="VERIFIED",
                ),
                LineageNodeV1(
                    kind="SOURCE_REFERENCE", public_id="source:src-1", version=1,
                    checksum="7" * 64, state="PARTIAL",
                ),
            ),
            edges=(
                edge("GOVERNED_BY_MANIFEST", anchor, manifest),
                edge("SUPPORTED_BY", anchor, "evidence:ev-1"),
                edge("SOURCED_FROM", anchor, "source:src-1"),
                edge("MATERIALIZED_FROM", "l3:L3-M01:NORMALIZED:artifact-1@1", anchor),
            ),
            missing_links=(),
        )  # fmt: skip


def _wiring() -> tuple[Any, Curated, Heads]:
    curated, heads = Curated(), Heads()
    composition = SimpleNamespace(
        metadata_lineage=SimpleNamespace(resolve_serving_head=heads, read_lineage=Lineage()),
        curated_store=SimpleNamespace(read=curated),
    )
    return build_layer4_dependencies(composition, POLICY_FILE), curated, heads


def _query(entity: str = ENTITY, purpose: str = "COMPLAINT_HANDLING") -> KnowledgeQueryV1:
    return KnowledgeQueryV1.model_validate(
        {
            "request_id": str(uuid4()),
            "organization_id": ORG,
            "purpose": purpose,
            "query_mode": "STRUCTURED",
            "structured_query": {"kind": "CUSTOMER", "identifier": entity},
            "scope_keys": [SCOPE],
            "snapshot_selector": {"mode": "CURRENT"},
            "top_k": 10,
            "page_size": 20,
            "deadline": (datetime.now(UTC) + timedelta(seconds=20)).isoformat(),
        }
    )


def _credential(*roles: str) -> object:
    principal = SimpleNamespace(principal_id="agent-1", organization_id=ORG, roles=roles, scopes=())
    return SimpleNamespace(state=SimpleNamespace(verified_principal=principal))


def _run(query: KnowledgeQueryV1, *roles: str) -> Any:
    wiring, curated, heads = _wiring()
    execute = ExecuteKnowledgeQuery(wiring.dependencies)
    return asyncio.run(execute.execute(query, _credential(*roles))), curated, heads


def test_structured_question_is_answered_partially_with_its_own_lineage() -> None:
    response, curated, _ = _run(_query(), "support_agent")
    # The only gap is the unresolved source provider (optional for a semantic fact).
    assert response.status == "PARTIAL"
    assert response.warnings == ("L4_M07_LINEAGE_INCOMPLETE",)
    statements = [item.payload.get("statement") for item in response.results]
    assert "customer.order_count = 2" in statements
    # The entity's own source record answers what it is, rendered as a plain value.
    assert "/customer_code = QH-CUST-001139" in statements
    # The policy's mask-email obligation hides the value and the statement repeating it.
    assert "kh001139@quanghuy.test" not in response.model_dump_json()
    assert any(pointer.endswith("/statement") for pointer in response.masked_fields)
    assert any(pointer.endswith("/value/value") for pointer in response.masked_fields)
    fact = next(item for item in response.results if item.payload.get("statement"))
    assert fact.payload["lineage_completeness"] == "PARTIAL"
    kinds = {item.evidence_id: item.kind for item in response.evidence}
    assert sorted(kinds[evidence_id] for evidence_id in fact.evidence_ids) == ["CURATED", "LINEAGE"]
    assert response.snapshot_bindings[0].manifest_id == MANIFEST
    # Store roles and purpose come from the policy file mapping, never the caller.
    sent = curated.requests[0].authorization
    assert sent.roles == ("curated-reader",) and sent.purpose_code == "ANALYTICS_READ"
    assert {request.query.query_kind for request in curated.requests} == {
        "GET_ENTITY",
        "LIST_FACTS",
        "LIST_ENTITY_RECORDS",
    }


def test_unknown_entity_is_no_match() -> None:
    response, _, _ = _run(_query(entity="ent_" + "0" * 32), "support_agent")
    assert response.status == "NO_MATCH" and not response.results


def test_policy_and_store_access_fail_closed() -> None:
    with pytest.raises(AccessDenied):
        _run(_query(purpose="MARKETING"), "support_agent")
    with pytest.raises(AccessDenied):
        _run(_query(), "guest")  # no reviewed store role for this principal


def test_a_head_moving_before_release_withholds_the_answer() -> None:
    wiring, _, heads = _wiring()
    execute = ExecuteKnowledgeQuery(wiring.dependencies)
    # The first resolve carries no expected token; the release revalidation does, and by then a
    # newer manifest replaced the head.
    heads.moved = True
    with pytest.raises(SnapshotUnavailable):
        asyncio.run(execute.execute(_query(), _credential("support_agent")))


def test_wiring_reports_truthful_capabilities() -> None:
    wiring, _, _ = _wiring()
    readiness = wiring.readiness
    assert readiness.dependency_ready("structured") and readiness.dependency_ready("lineage")
    assert not readiness.dependency_ready("semantic") and not readiness.dependency_ready("graph")


def test_a_slow_curated_read_is_bounded_by_the_request_deadline_not_the_step_share(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each planned step used to be cut at its static share of the deadline (a few seconds for
    STRUCTURED over two scopes): one slow WAN read failed the answer as L4_DEADLINE_EXCEEDED
    after ~15 s although the 30 s request deadline still had time."""
    from data_platform.layer4_access.m02_retrieval_planner.domain.budgets import PlanningBudget

    monkeypatch.setattr(
        PlanningBudget, "allocate", lambda self, modalities: tuple(50 for _ in modalities)
    )
    read = Curated.read

    def slow_read(self: Curated, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        __import__("time").sleep(0.2)
        return read(self, request)

    monkeypatch.setattr(Curated, "read", slow_read)
    response, curated, _ = _run(_query(), "support_agent")
    assert response.status == "PARTIAL"
    assert "customer.order_count = 2" in [
        item.payload.get("statement") for item in response.results
    ]
    assert len(curated.requests) >= 3
