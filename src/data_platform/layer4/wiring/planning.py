"""M01 ``PlannerPort`` over the real L4-M02 retrieval planner.

Structured questions: ``structured_query`` with a canonical entity id (``ent_…``) of a customer,
order or ticket. The semantics always ask for source lineage, because the composer admits a
factual assertion only with claim-specific lineage (L4-M07 matrix).

Text questions (``text_query``): ``RELEVANT_TEXT`` / ``DISCOVERY_ONLY`` over the scopes whose
vector projection serves a profile this process can prepare (``semantic.ServingProfileReader``);
``AUTO`` plans lexical plus dense when both are served. Name and graph questions are later steps
and fail closed here with an honest unavailable error.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any, Protocol

from data_platform.layer4.composition import RetrievalPlannerFacade
from data_platform.layer4.retrieval_planner.public.v1.planning import (
    PlanningDecisionV1,
    PlanningRequestV1,
    RetrievalStepV1,
)
from data_platform.layer4.unified_access.domain.errors import (
    AccessDenied,
    BudgetExceeded,
    DependencyUnavailable,
    InvariantViolation,
    SnapshotUnavailable,
)
from data_platform.layer4.unified_access.domain.outcomes import Requirement
from data_platform.layer4.unified_access.domain.snapshots import SnapshotSet
from data_platform.layer4.unified_access.ports.planner import PlanBranch, RetrievalPlan
from data_platform.layer4.unified_access.ports.policy import AuthorizedContext
from data_platform.layer4.unified_access.public.v1 import KnowledgeQueryV1

from .grant import PlannedStep, RequestGrant
from .semantic import ServingProfileReader, TextState, planner_capability, query_checksum


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


RULE_SET = {"id": "l4-m02-closed-rules", "version": 1, "checksum": _sha("l4-m02-closed-rules:1")}
_ANCHOR_KINDS = {"CUSTOMER": "CUSTOMER", "ORDER": "ORDER", "TICKET": "TICKET_COMPLAINT"}
_PRODUCERS = {
    "CURATED": "data-platform.l3.m01.curated-read.v1",
    "LINEAGE": "data-platform.l3.m04.lineage-read.v1",
}
_STATUS_ERRORS: dict[str, type[Exception]] = {
    "POLICY_CONTEXT_UNUSABLE": AccessDenied,
    "SNAPSHOT_UNUSABLE": SnapshotUnavailable,
    "BUDGET_UNSATISFIABLE": BudgetExceeded,
}


class Clock(Protocol):
    def now(self) -> datetime: ...


_TEXT_MODES = {"AUTO", "LEXICAL", "DENSE", "HYBRID"}


def _text_semantics(query: KnowledgeQueryV1) -> dict[str, Any]:
    text = str(query.text_query)
    if query.query_mode not in _TEXT_MODES:
        raise InvariantViolation("query mode does not fit a text question")
    return {
        "query_kind": "RELEVANT_TEXT",
        "requested_mode": query.query_mode,
        "evidence_requirement": "DISCOVERY_ONLY",
        "query_checksum": query_checksum(text),
    }


def _semantics(query: KnowledgeQueryV1, scope: str) -> dict[str, Any]:
    structured = query.structured_query
    if structured is None:
        return _text_semantics(query)
    anchor_kind = _ANCHOR_KINDS.get(structured.kind)
    if anchor_kind is None:
        raise InvariantViolation("structured query kind is not supported yet")
    if not structured.identifier.startswith("ent_"):
        raise InvariantViolation("a canonical entity id (ent_…) is required")
    if query.query_mode not in {"AUTO", "STRUCTURED", "LINEAGE"}:
        raise InvariantViolation("query mode does not fit a structured question")
    return {
        "query_kind": "EXACT_ENTITY",
        "requested_mode": "STRUCTURED",
        "evidence_requirement": "SOURCE_REQUIRED",
        "anchor": {
            "anchor_kind": anchor_kind,
            "stable_id": structured.identifier,
            "verification": "INPUT_VERIFIED",
            "scope_key": scope,
        },
    }


class M02PlannerPort:
    def __init__(
        self,
        planner: RetrievalPlannerFacade,
        clock: Clock,
        text_profiles: ServingProfileReader | None = None,
    ) -> None:
        self._planner = planner
        self._clock = clock
        self._text_profiles = text_profiles

    async def plan(
        self,
        query: KnowledgeQueryV1,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
    ) -> RetrievalPlan:
        grant = context.opaque
        if not isinstance(grant, RequestGrant):
            raise AccessDenied("authorized context was not issued by the policy port")
        scopes = tuple(sorted(grant.bindings))
        if scopes != tuple(sorted(item.scope_key for item in snapshots.bindings)):
            raise SnapshotUnavailable("planner snapshots differ from resolved bindings")
        capabilities = [
            {
                "scope_key": scope,
                "modality": modality,
                "state": "AVAILABLE",
                "producer": {"id": producer, "version": 1, "checksum": _sha(producer)},
                "supported_filter_dimensions": ["SCOPE"],
                "selector_modes": ["CURRENT"],
            }
            for scope in scopes
            for modality, producer in _PRODUCERS.items()
        ]
        if query.text_query is not None:
            if self._text_profiles is None:
                raise DependencyUnavailable("text questions are not enabled in this runtime")
            text: TextState = await self._text_profiles.discover(
                grant, query.text_query, query.top_k
            )
            grant.text = text
            scopes = tuple(sorted(text.profiles))
            capabilities = [
                planner_capability(scope, profile)
                for scope in scopes
                for profile in text.profiles[scope].values()
            ]
        remaining = int((query.deadline - self._clock.now().astimezone(UTC)).total_seconds() * 1000)
        request = PlanningRequestV1.model_validate(
            {
                "request_id": str(query.request_id),
                "correlation_id": grant.correlation_id,
                "organization_id": grant.context.organization_id,
                "query": _semantics(query, scopes[0]),
                "authorization": {
                    "principal_id": grant.context.principal_id,
                    "organization_id": grant.context.organization_id,
                    "purpose_code": grant.context.purpose,
                    "policy": {
                        "id": grant.context.policy_id,
                        "version": grant.context.policy_revision,
                        "checksum": grant.policy_checksum,
                    },
                    "permitted_scope_keys": list(scopes),
                    "filters": {"scope_keys": list(scopes)},
                },
                "snapshot_bindings": [
                    {
                        "binding_ref": binding.binding_ref,
                        "organization_id": binding.organization_id,
                        "scope_key": binding.scope_key,
                        "selector_mode": binding.selector_mode,
                        "manifest_id": binding.manifest_id,
                        "manifest_version": binding.manifest_version,
                        "manifest_checksum": binding.manifest_checksum,
                        "receipt_id": binding.receipt_id,
                        "receipt_checksum": binding.receipt_checksum,
                        "head_token": binding.head_token,
                        "store_projection_versions": binding.store_projection_versions,
                    }
                    for binding in (grant.bindings[scope] for scope in scopes)
                ],
                "capabilities": capabilities,
                "budget": {
                    "remaining_deadline_ms": max(1, remaining),
                    "max_scopes": 4,
                    "max_steps": 16,
                    "max_dependencies_per_step": 4,
                    "max_concurrency": 4,
                    "top_k": query.top_k,
                    "page_size": query.page_size,
                    "max_hops": 3,
                    "max_nodes": 100,
                    "lineage_limit": 100,
                    "lineage_max_edges": 12,
                    "predecessor_fan_out": 20,
                },
                "rule_set": RULE_SET,
            }
        )
        decision = self._planner.plan(request)
        if decision.status != "PLANNED" or decision.plan is None:
            error = _STATUS_ERRORS.get(str(decision.status), DependencyUnavailable)
            raise error(f"planner could not plan the question ({decision.reason_code})")
        grant.plan = decision
        return RetrievalPlan(
            plan_id=decision.plan.plan_id,
            branches=tuple(_branch(step, grant) for step in decision.plan.steps),
        )


def _branch(step: RetrievalStepV1, grant: RequestGrant) -> PlanBranch:
    return PlanBranch(
        branch_id=step.step_id,
        modality=step.modality,
        requirement=Requirement(step.necessity),
        budget_ms=step.timeout_ms,
        depends_on=tuple(step.depends_on),
        opaque=PlannedStep(step, grant),
    )


def plan_of(grant: RequestGrant) -> PlanningDecisionV1:
    if grant.plan is None:
        raise DependencyUnavailable("no accepted plan for this request")
    return grant.plan  # type: ignore[no-any-return]


__all__ = ["RULE_SET", "M02PlannerPort", "plan_of"]
