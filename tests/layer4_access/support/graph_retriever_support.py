"""Reusable deterministic fixtures for L4-M05 local verification."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from data_platform.layer4_access.m05_graph_retriever.application import (
    GraphExecution,
    GraphReadOutcome,
    GraphReadRequest,
)
from data_platform.layer4_access.m05_graph_retriever.domain.bindings import SnapshotBinding
from data_platform.layer4_access.m05_graph_retriever.domain.capabilities import (
    FilterDimension,
    FilterProof,
    GraphCapability,
    ProofState,
)
from data_platform.layer4_access.m05_graph_retriever.domain.topology import (
    GraphNode,
    GraphPath,
    StoredEdge,
)
from data_platform.layer4_access.m05_graph_retriever.domain.values import (
    Anchor,
    Authorization,
    Direction,
    Directive,
    EntityType,
    ExecutionBudget,
    MembershipState,
    QueryFamily,
    RelationType,
    SelectorMode,
    VersionRef,
)
from data_platform.layer4_access.m05_graph_retriever.public.v1 import GraphExecutionRequestV1

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64
SHA_D = "d" * 64
EXAMPLES = Path("specs/l4-m05-graph-retriever/contracts/examples")


def public_request_data() -> dict[str, Any]:
    return deepcopy(json.loads((EXAMPLES / "current-neighbors-success-v1.json").read_text()))


def public_request(**updates: Any) -> GraphExecutionRequestV1:
    value = public_request_data()
    value.update(updates)
    return GraphExecutionRequestV1.model_validate(value)


def binding(*, mode: SelectorMode = SelectorMode.CURRENT) -> SnapshotBinding:
    if mode is SelectorMode.CURRENT:
        return SnapshotBinding(
            mode,
            "binding-1",
            "org-a",
            "scope-a",
            "manifest-a",
            2,
            SHA_A,
            receipt_id="receipt-a",
            receipt_checksum=SHA_B,
            head_token=SHA_A,
            graph_projection_version=2,
            attestation=VersionRef("attestation", "1", SHA_C),
        )
    return SnapshotBinding(
        mode,
        "binding-1",
        "org-a",
        "scope-a",
        "manifest-a",
        1,
        SHA_A,
        historical_access_reason="incident review",
        history_permission=VersionRef("history", "1", SHA_C),
    )


def authorization() -> Authorization:
    return Authorization(
        "principal-a",
        "org-a",
        ("GRAPH_READ",),
        "SUPPORT",
        VersionRef("policy", "1", SHA_D),
        ("scope-a",),
        (),
    )


def directive(
    *, family: QueryFamily = QueryFamily.PATH, direction: Direction = Direction.OUTGOING
) -> Directive:
    return Directive(
        family,
        Anchor(EntityType.CUSTOMER, "customer-1"),
        Anchor(EntityType.ORDER, "order-1") if family is QueryFamily.PATH else None,
        (EntityType.CUSTOMER, EntityType.ORDER),
        (RelationType.PLACED,),
        direction,
    )


def proofs(*, state: ProofState = ProofState.SUPPORTED_PRE_TRAVERSAL) -> tuple[FilterProof, ...]:
    return tuple(
        FilterProof(dimension, state, SHA_D)
        for dimension in (
            FilterDimension.ORGANIZATION,
            FilterDimension.SCOPE,
            FilterDimension.ENTITY_TYPE,
            FilterDimension.RELATION_TYPE,
            FilterDimension.DIRECTION,
            FilterDimension.PURPOSE,
        )
    )


def capability(**updates: str) -> GraphCapability:
    values = {
        "state": "AVAILABLE",
        "binding_proof": "REQUEST_SCOPED_PRODUCER_GUARANTEE",
        "edge_evidence": "MISSING",
        "cursor_profile": "DISABLED",
    }
    values.update(updates)
    return GraphCapability(VersionRef("l3-graph", "1.0", SHA_C), **values)


def execution(
    *,
    graph_directive: Directive | None = None,
    graph_binding: SnapshotBinding | None = None,
    filter_proofs: tuple[FilterProof, ...] | None = None,
    graph_capability: GraphCapability | None = None,
    budget: ExecutionBudget | None = None,
) -> GraphExecution:
    return GraphExecution(
        "request-1",
        "correlation-1",
        "org-a",
        authorization(),
        graph_binding or binding(),
        graph_directive or directive(),
        filter_proofs or proofs(),
        graph_capability or capability(),
        budget or ExecutionBudget(3, 10, 1000, 5000, 0),
    )


def path(
    *,
    membership: MembershipState = MembershipState.CURRENT,
    reverse: bool = False,
    edge_evidence: bool = False,
) -> GraphPath:
    customer = GraphNode(
        "customer-1",
        EntityType.CUSTOMER,
        SHA_A,
        "artifact-customer",
        SHA_B,
        membership,
        ("evidence-customer",),
    )
    order = GraphNode(
        "order-1",
        EntityType.ORDER,
        SHA_A,
        "artifact-order",
        SHA_C,
        membership,
        ("evidence-order",),
    )
    edge = StoredEdge(
        "relation-1",
        RelationType.PLACED,
        1,
        SHA_D,
        "customer-1",
        EntityType.CUSTOMER,
        "order-1",
        EntityType.ORDER,
        membership,
        ("evidence-edge",) if edge_evidence else (),
    )
    return GraphPath((order, customer) if reverse else (customer, order), (edge,))


class FakePort:
    def __init__(self, outcomes: tuple[GraphReadOutcome, ...]) -> None:
        self.outcomes = list(outcomes)
        self.requests: list[GraphReadRequest] = []

    def read(self, request: GraphReadRequest) -> GraphReadOutcome:
        self.requests.append(request)
        return self.outcomes.pop(0)


class FakeClock:
    def __init__(self, values: tuple[int, ...] = (0,)) -> None:
        self.values = list(values)
        self.last = values[-1]

    def monotonic_ms(self) -> int:
        if self.values:
            self.last = self.values.pop(0)
        return self.last


class FakeCancellation:
    def __init__(self, values: tuple[bool, ...] = (False,)) -> None:
        self.values = list(values)

    def cancelled(self) -> bool:
        return self.values.pop(0) if self.values else False


class FakeTelemetry:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, int | str | bool]]] = []

    def record(self, event: str, fields: dict[str, int | str | bool]) -> None:
        self.events.append((event, fields))


__all__ = [
    "EXAMPLES",
    "SHA_A",
    "SHA_B",
    "SHA_C",
    "SHA_D",
    "FakeCancellation",
    "FakeClock",
    "FakePort",
    "FakeTelemetry",
    "authorization",
    "binding",
    "capability",
    "directive",
    "execution",
    "path",
    "proofs",
    "public_request",
    "public_request_data",
]
