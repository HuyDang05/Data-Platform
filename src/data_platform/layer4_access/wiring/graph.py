"""Typed relationship questions: the real L4-M05 branch over the public L3-M03 graph read.

M02 plans ``TYPED_RELATIONSHIP`` as a STRUCTURED step (the anchor must exist in the curated
snapshot) followed by a GRAPH step that depends on it. The GRAPH step reads ``NEIGHBORS`` of that
anchor under the same CURRENT binding: L3-M03 binds the read to the manifest checksum, so a graph
that lags the head answers ``NOT_READY`` instead of serving another snapshot.

L3-M03 publishes evidence pointers for nodes (the L2-M05 entity snapshot) and, since graph
migration ``l3m03_0004``, for edges (the sealed L2-M05 relation record). An edge that still comes
back without a pointer is kept by L4-M05/M07 as an evidence gap, never as a fact.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass
from typing import Any

from data_platform.layer3_storage.m03_knowledge_graph.public.v1 import (
    GraphReadRequestV1,
    GraphReadResultV1,
    SafeErrorV1,
)
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DeadlineExceeded,
    DependencyUnavailable,
    SnapshotUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.outcomes import BranchState
from data_platform.layer4_access.m01_unified_access.domain.snapshots import SnapshotSet
from data_platform.layer4_access.m01_unified_access.ports.planner import PlanBranch
from data_platform.layer4_access.m01_unified_access.ports.policy import AuthorizedContext
from data_platform.layer4_access.m01_unified_access.ports.retrievers import RetrievalOutcome
from data_platform.layer4_access.m05_graph_retriever.composition import build_graph_retriever
from data_platform.layer4_access.m05_graph_retriever.infrastructure.l3_graph import (
    L3GraphReadAdapter,
)
from data_platform.layer4_access.m05_graph_retriever.public.v1 import (
    GraphExecutionRequestV1,
    GraphRetrievalResultV1,
)

from .grant import PlannedStep, RequestGrant


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


GRAPH_CONTRACT = "data-platform.l4.m05.graph-result.v1"
GRAPH_PRODUCER = "data-platform.l3.m03.graph-read.v1"
ENTITY_TYPES = ("CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT_MENTION")
RELATION_TYPES = (
    "PLACED",
    "RAISED_BY",
    "CONCERNS_ORDER",
    "MENTIONS",
    "COREFERS_WITH",
    "MENTIONS_POLICY",
)
#: AuraDB read latency is ~0.3 s warm but the first routed read can take > 1 s.
GRAPH_TIMEOUT_MS = 5000
_PROOF_DIMENSIONS = (
    "ORGANIZATION",
    "SCOPE",
    "ENTITY_TYPE",
    "RELATION_TYPE",
    "DIRECTION",
    "PURPOSE",
)
_FAILURES: dict[str, type[Exception]] = {
    "DENIED": AccessDenied,
    "TENANT_MISMATCH": AccessDenied,
    "VISIBILITY_MISMATCH": SnapshotUnavailable,
    "DEADLINE_EXCEEDED": DeadlineExceeded,
}


@dataclass(frozen=True, slots=True)
class GraphDirective:
    """The typed relationship the caller asked about (anchor plus allowlists)."""

    anchor_type: str
    anchor_id: str
    entity_types: tuple[str, ...]
    relation_types: tuple[str, ...]
    direction: str = "BOTH"


def directive_for(anchor_type: str, anchor_id: str) -> GraphDirective:
    # An ORDER → DOCUMENT_MENTION path is not published by L3-M03 (M02 refuses to plan it).
    entity_types = tuple(
        item for item in ENTITY_TYPES if not (anchor_type == "ORDER" and item == "DOCUMENT_MENTION")
    )
    return GraphDirective(anchor_type, anchor_id, entity_types, RELATION_TYPES)


class L3GraphPort:
    """``GraphReadPortV1`` over the composed L3-M03 read use cases (neighbors / paths)."""

    def __init__(self, knowledge_graph: Any) -> None:
        self._graph = knowledge_graph

    def read(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        service = self._graph.neighbors if request.query == "NEIGHBORS" else self._graph.paths
        if service is None:
            return _graph_error("UNAVAILABLE", "GRAPH_UNAVAILABLE", retryable=True)
        try:
            result: GraphReadResultV1 = service.execute(request)
        except Exception as error:  # owner errors are typed by code, never by message
            if str(getattr(error, "code", "")).endswith("UNAUTHORIZED"):
                return _graph_error("DENIED", "GRAPH_FORBIDDEN", retryable=False)
            return _graph_error("UNAVAILABLE", "GRAPH_READ_FAILED", retryable=True)
        return result


def _graph_error(status: str, code: str, *, retryable: bool) -> GraphReadResultV1:
    return GraphReadResultV1.model_validate(
        {
            "status": status,
            "error": SafeErrorV1(
                code=code, retryable=retryable, safe_message="graph read was not served"
            ).model_dump(),
        }
    )


class GraphBranch:
    def __init__(self, knowledge_graph: Any) -> None:
        self._facade = build_graph_retriever(
            port=L3GraphReadAdapter(L3GraphPort(knowledge_graph), accepted_producer_contract=True),
            accepted_m02_directive=True,
            accepted_m08_filter_contract=True,
            accepted_l3_graph_contract=True,
        )

    async def execute(
        self,
        branch: PlanBranch,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
        deadline_monotonic: float,
    ) -> RetrievalOutcome:
        del snapshots
        grant = context.opaque
        planned = branch.opaque
        if not isinstance(grant, RequestGrant) or not isinstance(planned, PlannedStep):
            raise AccessDenied("branch was not authorized and planned by this wiring")
        directive = grant.graph
        if not isinstance(directive, GraphDirective):
            raise DependencyUnavailable("graph branch without a typed relationship question")
        step = planned.step
        # The anchor must exist in the same curated snapshot before the graph is read.
        anchored = any(
            (grant.results.get(dependency) or {}).get("status") == "SUCCEEDED"
            for dependency in step.depends_on
        )
        if not anchored:
            # The anchor is not in this snapshot: an honest empty read, the graph is not called.
            result = _not_called(grant, step)
            grant.results[step.step_id] = result
        else:
            request = self._request(grant, step, directive, deadline_monotonic)
            public: GraphRetrievalResultV1 = await asyncio.to_thread(self._facade.retrieve, request)
            result = public.model_dump(mode="json")
            grant.results[step.step_id] = result
        if result.get("status") == "NO_MATCH":
            return RetrievalOutcome(branch.branch_id, BranchState.EMPTY)
        if result.get("status") == "SUCCEEDED":
            return RetrievalOutcome(
                branch.branch_id, BranchState.SUCCEEDED, tuple(result.get("candidates") or ())
            )
        if branch.requirement.value == "REQUIRED":
            status = str(result.get("status"))
            raise _FAILURES.get(status, DependencyUnavailable)(f"required graph step {status}")
        return RetrievalOutcome(branch.branch_id, BranchState.FAILED, warning_code="BRANCH_FAILED")

    @staticmethod
    def _request(
        grant: RequestGrant, step: Any, directive: GraphDirective, deadline_monotonic: float
    ) -> GraphExecutionRequestV1:
        binding = grant.binding_by_ref(step.binding_ref)
        policy = {
            "id": grant.context.policy_id,
            "version": str(grant.context.policy_revision),
            "checksum": grant.policy_checksum,
        }
        scopes = [binding.scope_key]
        return GraphExecutionRequestV1.model_validate(
            {
                "contract": "data-platform.l4.m05.graph-execution.v1",
                "schema_version": "1.0",
                "request_id": grant.context.request_id,
                "correlation_id": grant.correlation_id,
                "organization_id": grant.context.organization_id,
                "plan_id": grant.plan.plan.plan_id,
                "step": {
                    "step_id": step.step_id,
                    "necessity": step.necessity,
                    "on_failure": step.on_failure,
                },
                "authorization": {
                    "principal_id": grant.context.principal_id,
                    "organization_id": grant.context.organization_id,
                    "roles": list(grant.store_roles.graph),
                    "purpose_code": grant.store_purpose,
                    "policy": policy,
                    "permitted_scope_keys": scopes,
                },
                "binding": {
                    "mode": "CURRENT",
                    "binding_ref": binding.binding_ref,
                    "organization_id": binding.organization_id,
                    "scope_key": binding.scope_key,
                    "manifest_id": binding.manifest_id,
                    "manifest_version": binding.manifest_version,
                    "manifest_checksum": binding.manifest_checksum,
                    "receipt_id": binding.receipt_id,
                    "receipt_checksum": binding.receipt_checksum,
                    "head_token": binding.head_token,
                    "attestation": {
                        "id": binding.attestation_ref,
                        "version": "1",
                        "checksum": binding.receipt_checksum,
                    },
                },
                "directive": {
                    "query_family": "NEIGHBORS",
                    "anchor": {
                        "entity_type": directive.anchor_type,
                        "stable_id": directive.anchor_id,
                    },
                    "entity_types": list(directive.entity_types),
                    "relation_types": list(directive.relation_types),
                    "direction": directive.direction,
                },
                "filter_proofs": [
                    {
                        "dimension": dimension,
                        "state": "SUPPORTED_PRE_TRAVERSAL",
                        "producer_contract_checksum": _sha(GRAPH_PRODUCER),
                    }
                    for dimension in _PROOF_DIMENSIONS
                ],
                "capability": {
                    "producer": {
                        "id": GRAPH_PRODUCER,
                        "version": "1",
                        "checksum": _sha(GRAPH_PRODUCER),
                    },
                    "state": "AVAILABLE",
                    "binding_proof": "REQUEST_SCOPED_PRODUCER_GUARANTEE",
                    "edge_evidence": "PUBLIC_POINTERS",
                    "cursor_profile": "DISABLED",
                },
                "budget": {
                    "max_depth": 1,
                    "limit": min(100, step.limits.max_nodes or 50),
                    "timeout_ms": GRAPH_TIMEOUT_MS,
                    "remaining_deadline_ms": max(
                        1, int((deadline_monotonic - time.monotonic()) * 1000)
                    ),
                    "max_transient_retries": 1,
                },
            }
        )


def _not_called(grant: RequestGrant, step: Any) -> dict[str, Any]:
    return GraphRetrievalResultV1.model_validate(
        {
            "contract": GRAPH_CONTRACT,
            "schema_version": "1.0",
            "request_id": grant.context.request_id,
            "correlation_id": grant.correlation_id,
            "organization_id": grant.context.organization_id,
            "plan_id": grant.plan.plan.plan_id,
            "step_id": step.step_id,
            "status": "NO_MATCH",
            "query_family": "NEIGHBORS",
            "policy_checksum": grant.policy_checksum,
            "binding_ref": step.binding_ref,
            "candidates": [],
            "outcome": {"producer_status": "NOT_CALLED", "attempt_count": 0, "graph_call_count": 0},
            "graph_call_count": 0,
            "warning_codes": [],
            "error": None,
        }
    ).model_dump(mode="json")


__all__ = [
    "GRAPH_CONTRACT",
    "GraphBranch",
    "GraphDirective",
    "L3GraphPort",
    "directive_for",
]
