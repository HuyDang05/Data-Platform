"""Free-text and business-code questions: identity lookup through L3-M01, then one-intent plans."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
)
from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import AccessDenied
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer4_access.wiring import build_layer4_dependencies

from .test_graph_question_journey import Graph
from .test_structured_question_journey import (
    ENTITY,
    ENTITY_ITEM,
    ORG,
    POLICY_FILE,
    SCOPE,
    Curated,
    Heads,
    Lineage,
    _item,
)

pytestmark = pytest.mark.integration
OTHER = "ent_" + "e" * 32
#: (key kind, normalized-enough value) -> entities the fake lookup index returns.
INDEX = {
    ("NAME", "thanh dang"): (ENTITY,),
    ("CODE", "QH-CUST-001139"): (ENTITY,),
    ("EMAIL", "kh001139@quanghuy.test"): (ENTITY,),
}
PREFIX = {"tran": (ENTITY, OTHER)}


def _fold(value: str) -> str:
    from data_platform.layer3_storage.m01_curated_store.domain.lookup_keys import fold_name

    return fold_name(value)


class LookupCurated(Curated):
    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        query = request.query
        if query.query_kind != "LOOKUP_ENTITY":
            return super().read(request)
        self.requests.append(request)
        value = _fold(query.value) if query.key_kind == "NAME" else query.value
        if query.match == "PREFIX":
            ids = next((ids for key, ids in PREFIX.items() if key.startswith(value)), ())
        else:
            ids = INDEX.get((query.key_kind, value), ())
        items = [
            ENTITY_ITEM
            if entity == ENTITY
            else _item({**ENTITY_ITEM["body"], "entity_id": entity, "row_key": f"other:{entity}"})
            for entity in ids
        ]
        return CuratedReadResponseV1.model_validate(
            {
                "organization_id": ORG,
                "correlation_id": request.correlation_id,
                "status": "OK",
                "items": items,
            }
        )


def _run(
    *,
    text: str | None = None,
    structured: dict[str, str] | None = None,
    mode: str = "AUTO",
    role: str = "support_agent",
) -> tuple[Any, LookupCurated, Graph]:
    curated, graph = LookupCurated(), Graph()
    composition = SimpleNamespace(
        metadata_lineage=SimpleNamespace(resolve_serving_head=Heads(), read_lineage=Lineage()),
        curated_store=SimpleNamespace(read=curated),
        knowledge_graph=SimpleNamespace(status="AVAILABLE", neighbors=graph, paths=None),
    )
    wiring = build_layer4_dependencies(composition, POLICY_FILE)
    payload: dict[str, Any] = {
        "request_id": str(uuid4()),
        "organization_id": ORG,
        "purpose": "COMPLAINT_HANDLING",
        "query_mode": mode,
        "scope_keys": [SCOPE],
        "snapshot_selector": {"mode": "CURRENT"},
        "top_k": 10,
        "page_size": 20,
        "deadline": (datetime.now(UTC) + timedelta(seconds=20)).isoformat(),
    }
    if text is not None:
        payload["text_query"] = text
    if structured is not None:
        payload["structured_query"] = structured
    principal = SimpleNamespace(
        principal_id="agent-1", organization_id=ORG, roles=(role,), scopes=()
    )
    credential = SimpleNamespace(state=SimpleNamespace(verified_principal=principal))
    response = asyncio.run(
        ExecuteKnowledgeQuery(wiring.dependencies).execute(
            KnowledgeQueryV1.model_validate(payload), credential
        )
    )
    return response, curated, graph


def _kinds(curated: LookupCurated) -> list[str]:
    return [request.query.query_kind for request in curated.requests]


def test_a_named_customer_is_resolved_then_answered_with_its_facts() -> None:
    response, curated, graph = _run(text="Khách hàng Thành Đặng có thông tin gì?")
    assert _kinds(curated)[0] == "LOOKUP_ENTITY"
    lookup = curated.requests[0]
    assert lookup.query.key_kind == "NAME" and lookup.query.entity_types == ("CUSTOMER",)
    assert lookup.authorization.roles == ("curated-reader",)  # server-derived store role
    assert "GET_ENTITY" in _kinds(curated) and not graph.requests
    assert response.status == "PARTIAL"
    assert "customer.order_count = 2" in [
        item.payload.get("statement") for item in response.results
    ]
    # The entity itself is context, not a claim: it is labelled, never left blank.
    context = [
        item.payload
        for item in response.results
        if item.payload.get("gap_codes") == ["NO_ASSERTION"]
    ]
    assert context and all(item["wording_strength"] == "CONTEXT_ONLY" for item in context)
    assert f"CUSTOMER {ENTITY}" in [item["statement"] for item in context]


def test_a_relationship_question_reads_the_graph_for_the_resolved_entity() -> None:
    response, _, graph = _run(text="Các đơn hàng của khách hàng Thành Đặng")
    assert graph.requests and graph.requests[0].anchor_stable_id == ENTITY
    assert response.status == "ANSWERED"
    assert {item.result_type for item in response.results} >= {"PATH"}


def test_a_business_code_in_structured_query_is_resolved() -> None:
    response, curated, _ = _run(structured={"kind": "CUSTOMER", "identifier": "QH-CUST-001139"})
    assert curated.requests[0].query.key_kind == "CODE"
    assert response.status == "PARTIAL"


def test_a_prefix_naming_two_customers_needs_disambiguation() -> None:
    response, curated, graph = _run(text="khách hàng Trần có mấy đơn")
    assert [request.query.match for request in curated.requests] == ["EXACT", "PREFIX"]
    assert response.status == "NEEDS_DISAMBIGUATION" and not response.results
    assert "L4_IDENTITY_AMBIGUOUS" in response.warnings
    assert "GET_ENTITY" not in _kinds(curated) and not graph.requests


def test_an_unknown_name_is_an_honest_no_match() -> None:
    response, curated, _ = _run(text="Khách hàng Nguyễn Văn Zed")
    assert response.status == "NO_MATCH" and "L4_IDENTITY_NOT_FOUND" in response.warnings
    assert "GET_ENTITY" not in _kinds(curated)


def test_contact_lookups_need_pii_access() -> None:
    with pytest.raises(AccessDenied):
        _run(text="email kh001139@quanghuy.test là của ai")
    response, _, _ = _run(text="email kh001139@quanghuy.test là của ai", role="data_steward")
    assert response.status in {"ANSWERED", "PARTIAL"}


def test_a_question_without_identity_stays_a_text_question() -> None:
    # No vector store is composed here: the text path fails closed instead of guessing an entity.
    from data_platform.layer4_access.m01_unified_access.domain.errors import DependencyUnavailable

    with pytest.raises(DependencyUnavailable):
        _run(text="chính sách đổi trả hàng")


class BrokenLookup(LookupCurated):
    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        if request.query.query_kind == "LOOKUP_ENTITY":
            raise RuntimeError("relation m01_member_output_refs does not exist")
        return super().read(request)


def test_a_store_fault_during_lookup_is_a_safe_unavailable_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from data_platform.layer4_access.m01_unified_access.domain.errors import DependencyUnavailable

    monkeypatch.setitem(globals(), "LookupCurated", BrokenLookup)
    with pytest.raises(DependencyUnavailable):
        _run(text="Khách QH-CUST-001139 là ai")
