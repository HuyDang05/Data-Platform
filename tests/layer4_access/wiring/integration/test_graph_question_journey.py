"""Typed relationship questions through L4-M01 with the real M02/M03/M05/M07/M08 wiring."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.public.v1 import (
    GraphEdgeV1,
    GraphNodeV1,
    GraphReadRequestV1,
    GraphReadResultV1,
    SafeErrorV1,
)
from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import DependencyUnavailable
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer4_access.wiring import build_layer4_dependencies

from .test_structured_question_journey import (
    ENTITY,
    MANIFEST_SHA,
    ORG,
    POLICY_FILE,
    SCOPE,
    Curated,
    Heads,
    Lineage,
)

pytestmark = pytest.mark.integration
ORDERS = ("ent_" + "a" * 32, "ent_" + "b" * 32)


def _node(stable_id: str, entity_type: str) -> GraphNodeV1:
    return GraphNodeV1(
        stable_id=stable_id,
        entity_type=entity_type,
        snapshot_checksum="c" * 64,
        artifact_id=f"artifact:{stable_id[-4:]}",
        artifact_checksum="d" * 64,
        membership_state="CURRENT",
        evidence_reference_ids=(f"evidence:{stable_id[-4:]}",),
    )


class Graph:
    def __init__(self, *, lagging: bool = False, edge_pointers: bool = True) -> None:
        self.requests: list[GraphReadRequestV1] = []
        self._lagging = lagging
        self._edge_pointers = edge_pointers

    def execute(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        self.requests.append(request)
        if self._lagging or request.selector.current_token != MANIFEST_SHA:
            return GraphReadResultV1(
                status="NOT_READY",
                error=SafeErrorV1(
                    code="VISIBILITY_LAG", retryable=False, safe_message="graph lags the head"
                ),
            )
        return GraphReadResultV1(
            status="READY",
            nodes=(_node(ENTITY, "CUSTOMER"), *(_node(order, "ORDER") for order in ORDERS)),
            edges=tuple(
                GraphEdgeV1(
                    relation_id=f"rel:{order[-4:]}",
                    relation_type="PLACED",
                    relation_version=1,
                    relation_checksum="e" * 64,
                    source_stable_id=ENTITY,
                    source_type="CUSTOMER",
                    target_stable_id=order,
                    target_type="ORDER",
                    membership_state="CURRENT",
                    evidence_reference_ids=(f"rel:{order[-4:]}",) if self._edge_pointers else (),
                )
                for order in ORDERS
            ),
        )


def _run(entity: str = ENTITY, *, graph: Graph | None = None) -> tuple[Any, Graph]:
    graph = graph or Graph()
    composition = SimpleNamespace(
        metadata_lineage=SimpleNamespace(resolve_serving_head=Heads(), read_lineage=Lineage()),
        curated_store=SimpleNamespace(read=Curated()),
        knowledge_graph=SimpleNamespace(status="AVAILABLE", neighbors=graph, paths=None),
    )
    wiring = build_layer4_dependencies(composition, POLICY_FILE)
    assert wiring.readiness.dependency_ready("graph")
    query = KnowledgeQueryV1.model_validate(
        {
            "request_id": str(uuid4()),
            "organization_id": ORG,
            "purpose": "COMPLAINT_HANDLING",
            "query_mode": "GRAPH",
            "structured_query": {"kind": "CUSTOMER", "identifier": entity},
            "scope_keys": [SCOPE],
            "snapshot_selector": {"mode": "CURRENT"},
            "top_k": 10,
            "page_size": 20,
            "deadline": (datetime.now(UTC) + timedelta(seconds=20)).isoformat(),
        }
    )
    principal = SimpleNamespace(
        principal_id="agent-1", organization_id=ORG, roles=("support_agent",), scopes=()
    )
    credential = SimpleNamespace(state=SimpleNamespace(verified_principal=principal))
    response = asyncio.run(ExecuteKnowledgeQuery(wiring.dependencies).execute(query, credential))
    return response, graph


def test_graph_question_reads_neighbors_under_the_manifest_checksum() -> None:
    response, graph = _run()
    sent = graph.requests[0]
    assert sent.selector.mode == "CURRENT" and sent.selector.current_token == MANIFEST_SHA
    assert sent.authorization.roles == ("GRAPH_READ",)
    assert sent.anchor_stable_id == ENTITY and sent.query == "NEIGHBORS"
    paths = [item for item in response.results if item.result_type == "PATH"]
    assert sorted(item.payload["target"]["stable_id"] for item in paths) == sorted(ORDERS)
    assert {item.payload["relation_type"] for item in paths} == {"PLACED"}
    # Every edge names its L2-M05 relation record: each relation is a proven fact.
    assert all(item.payload["wording_strength"] == "FACTUAL" for item in paths)
    assert all(not item.payload["gap_codes"] for item in paths)
    assert response.status == "ANSWERED", response.warnings
    assert {item.kind for item in response.evidence} >= {"GRAPH"}


def test_an_edge_without_a_published_pointer_stays_a_gap() -> None:
    # A relation version written before graph migration l3m03_0004 backfilled its pointer.
    response, _ = _run(graph=Graph(edge_pointers=False))
    paths = [item for item in response.results if item.result_type == "PATH"]
    assert paths and all(item.payload["wording_strength"] == "GAP_ONLY" for item in paths)
    assert response.status == "INSUFFICIENT_EVIDENCE"


def test_unknown_anchor_never_reads_the_graph() -> None:
    response, graph = _run("ent_" + "0" * 32)
    assert response.status == "NO_MATCH" and not graph.requests


def test_a_graph_lagging_the_head_fails_closed() -> None:
    with pytest.raises(DependencyUnavailable):
        _run(graph=Graph(lagging=True))


class IncomingEdgesGraph(Graph):
    """The anchor is the TARGET of RAISED_BY / MENTIONS: neighbours reached against the edge."""

    def execute(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        self.requests.append(request)
        ticket, mention = "ent_" + "e" * 32, "ent_" + "f" * 32

        def edge(relation: str, kind: str, source: str, source_type: str) -> GraphEdgeV1:
            return GraphEdgeV1(
                relation_id=f"rel:{kind}",
                relation_type=relation,
                relation_version=1,
                relation_checksum="e" * 64,
                source_stable_id=source,
                source_type=source_type,
                target_stable_id=ENTITY,
                target_type="CUSTOMER",
                membership_state="CURRENT",
                evidence_reference_ids=(f"rel:{kind}",),
            )

        return GraphReadResultV1(
            status="READY",
            nodes=(
                _node(ENTITY, "CUSTOMER"),
                _node(ticket, "TICKET_COMPLAINT"),
                _node(mention, "DOCUMENT_MENTION"),
            ),
            edges=(
                edge("RAISED_BY", "ticket", ticket, "TICKET_COMPLAINT"),
                edge("MENTIONS", "mention", mention, "DOCUMENT_MENTION"),
            ),
        )


def test_incoming_relations_are_walked_from_the_anchor() -> None:
    # A customer with a ticket or a document mention used to fail as an integrity mismatch.
    response, _ = _run(graph=IncomingEdgesGraph())
    paths = [item for item in response.results if item.result_type == "PATH"]
    assert response.status == "ANSWERED", response.warnings
    assert {item.payload["relation_type"] for item in paths} == {"RAISED_BY", "MENTIONS"}
    assert {item.payload["traversal_orientation"] for item in paths} == {"REVERSE"}
    assert all(item.payload["target"]["stable_id"] == ENTITY for item in paths)
