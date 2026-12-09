"""M01 ``PlannerPort`` over the real L4-M02 retrieval planner.

Entity questions name one customer, order or ticket — by ``structured_query`` (a canonical
``ent_…`` id or a business code) or inside a free-text question (``understanding``: an id, code,
e-mail, phone or name). A non-canonical identity is resolved first (``identity``: L3-M01
``LOOKUP_ENTITY`` under the request's own bindings): none → NO_MATCH, several →
NEEDS_DISAMBIGUATION, one → the question is planned with that anchor as

* ``EXACT_ENTITY`` (facts, always with source lineage: L4-M07 admits a fact only with it), or
* ``TYPED_RELATIONSHIP`` (GRAPH mode or a relationship cue: STRUCTURED anchor → GRAPH NEIGHBORS).

A free-text question that names no entity is a text question: ``RELEVANT_TEXT`` /
``DISCOVERY_ONLY`` over the scopes whose vector projection serves a profile this process can
prepare (``semantic.ServingProfileReader``); ``AUTO`` plans lexical plus dense when both are
served. One intent per question (M02 plans one query kind per request).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import NAMESPACE_URL, uuid5

from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    BudgetExceeded,
    DependencyUnavailable,
    InvariantViolation,
    SnapshotUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.outcomes import Requirement
from data_platform.layer4_access.m01_unified_access.domain.snapshots import SnapshotSet
from data_platform.layer4_access.m01_unified_access.ports.planner import PlanBranch, RetrievalPlan
from data_platform.layer4_access.m01_unified_access.ports.policy import AuthorizedContext
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer4_access.m02_retrieval_planner.composition import RetrievalPlannerFacade
from data_platform.layer4_access.m02_retrieval_planner.public.v1.planning import (
    PlanningDecisionV1,
    PlanningRequestV1,
    RetrievalStepV1,
)

from .grant import PlannedStep, RequestGrant
from .graph import GRAPH_PRODUCER, directive_for
from .identity import EntityResolver
from .semantic import ServingProfileReader, TextState, planner_capability, query_checksum
from .understanding import Identity, read_question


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


@dataclass(frozen=True, slots=True)
class EntityQuestion:
    """A question about one resolved entity (``graph``: its typed relationships)."""

    anchor_kind: str
    entity_id: str
    graph: bool
    #: Scopes the entity was resolved in (``()``: every bound scope).
    scopes: tuple[str, ...] = ()


def _semantics(
    query: KnowledgeQueryV1, scope: str, entity: EntityQuestion | None
) -> dict[str, Any]:
    if entity is None:
        return _text_semantics(query)
    anchor = {
        "anchor_kind": entity.anchor_kind,
        "stable_id": entity.entity_id,
        "verification": "INPUT_VERIFIED",
        "scope_key": scope,
    }
    if entity.graph:
        directive = directive_for(entity.anchor_kind, entity.entity_id)
        return {
            "query_kind": "TYPED_RELATIONSHIP",
            "requested_mode": "GRAPH",
            "evidence_requirement": "PATH_REQUIRED",
            "anchor": anchor,
            "entity_types": list(directive.entity_types),
            "relation_types": list(directive.relation_types),
            "direction": directive.direction,
        }
    return {
        "query_kind": "EXACT_ENTITY",
        "requested_mode": "STRUCTURED",
        "evidence_requirement": "SOURCE_REQUIRED",
        "anchor": anchor,
    }


def _empty_plan(query: KnowledgeQueryV1, *, ambiguous: bool) -> RetrievalPlan:
    return RetrievalPlan(
        plan_id=str(uuid5(NAMESPACE_URL, f"l4-wiring:{query.request_id}:identity")),
        branches=(),
        needs_disambiguation=ambiguous,
    )


class M02PlannerPort:
    def __init__(
        self,
        planner: RetrievalPlannerFacade,
        clock: Clock,
        text_profiles: ServingProfileReader | None = None,
        *,
        graph_enabled: bool = False,
        resolver: EntityResolver | None = None,
    ) -> None:
        self._planner = planner
        self._clock = clock
        self._text_profiles = text_profiles
        self._graph_enabled = graph_enabled
        self._resolver = resolver

    def enable_graph(self, planner: RetrievalPlannerFacade) -> None:
        """Switch to a planner that accepts CURRENT graph reads (L3-M03 recovered late)."""
        self._planner = planner
        self._graph_enabled = True

    async def _entity_question(
        self, query: KnowledgeQueryV1, grant: RequestGrant
    ) -> EntityQuestion | RetrievalPlan | None:
        """The entity asked about, an early (empty) plan, or None for a text question."""
        structured = query.structured_query
        if structured is not None:
            kind = _ANCHOR_KINDS.get(structured.kind)
            if kind is None:
                raise InvariantViolation("structured query kind is not supported yet")
            if query.query_mode not in {"AUTO", "STRUCTURED", "LINEAGE", "GRAPH"}:
                raise InvariantViolation("query mode does not fit a structured question")
            graph = query.query_mode == "GRAPH"
            if structured.identifier.startswith("ent_"):
                return EntityQuestion(kind, structured.identifier, graph)
            identity = Identity("CODE", structured.identifier, (kind,))
        else:
            reading = read_question(str(query.text_query), query.query_mode)
            if reading.intent == "TEXT":
                return None
            if reading.identity is None:
                raise InvariantViolation("the question names no customer, order or ticket")
            identity = reading.identity
            graph = reading.intent == "RELATIONSHIP"
        if self._resolver is None:
            raise DependencyUnavailable("identity lookups are not enabled in this runtime")
        resolution = await self._resolver.resolve(grant, identity)
        if resolution.status != "RESOLVED":
            return _empty_plan(query, ambiguous=resolution.status == "AMBIGUOUS")
        return EntityQuestion(
            str(resolution.anchor_kind), str(resolution.entity_id), graph, resolution.scopes
        )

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
        entity = await self._entity_question(query, grant)
        if isinstance(entity, RetrievalPlan):
            return entity
        if entity is not None and entity.scopes:
            scopes = entity.scopes  # where the identity was found; other scopes cannot answer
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
        if entity is not None and entity.graph:
            if not self._graph_enabled:
                raise DependencyUnavailable("graph questions are not enabled in this runtime")
            grant.graph = directive_for(entity.anchor_kind, entity.entity_id)
            capabilities.extend(
                {
                    "scope_key": scope,
                    "modality": "GRAPH",
                    "state": "AVAILABLE",
                    "producer": {
                        "id": GRAPH_PRODUCER,
                        "version": 1,
                        "checksum": _sha(GRAPH_PRODUCER),
                    },
                    "supported_filter_dimensions": ["SCOPE"],
                    "selector_modes": ["CURRENT"],
                }
                for scope in scopes
            )
        if entity is None:
            if self._text_profiles is None:
                raise DependencyUnavailable("text questions are not enabled in this runtime")
            text: TextState = await self._text_profiles.discover(
                grant, str(query.text_query), query.top_k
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
                "query": _semantics(query, scopes[0], entity),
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
