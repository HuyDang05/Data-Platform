"""Capability-gated composition for stateless Layer 4 modules."""

from dataclasses import dataclass

from .retrieval_planner.adapters import authorized_values, to_capabilities, to_snapshot_bindings
from .retrieval_planner.application import PlanningContext, PlanRetrieval
from .retrieval_planner.domain.budgets import PlanningBudget
from .retrieval_planner.domain.errors import PlannerError, ReasonCode
from .retrieval_planner.domain.plans import DecisionStatus, PlanningDecision
from .retrieval_planner.domain.values import (
    EntityKind,
    EvidenceRequirement,
    ExactAnchor,
    QueryKind,
    QueryMode,
    QuerySemantics,
    VersionRef,
)
from .retrieval_planner.public.v1.common import VersionedRefV1
from .retrieval_planner.public.v1.planning import (
    EffectiveBudgetV1,
    EffectiveFiltersV1,
    ExactAnchorV1,
    PlanBindingV1,
    PlanningDecisionV1,
    PlanningRequestV1,
    ProfileBindingV1,
    RetrievalPlanV1,
    RetrievalStepV1,
    StepLimitsV1,
)


def _query(request: PlanningRequestV1) -> QuerySemantics:
    value = request.query

    def anchor(item: ExactAnchorV1 | None) -> ExactAnchor | None:
        if item is None:
            return None
        return ExactAnchor(
            kind=EntityKind(item.anchor_kind),
            stable_id=item.stable_id,
            scope_key=item.scope_key,
            producer_step_id=item.producer_step_id,
        )

    return QuerySemantics(
        kind=QueryKind(value.query_kind),
        mode=QueryMode(value.requested_mode),
        evidence=EvidenceRequirement(value.evidence_requirement),
        anchor=anchor(value.anchor),
        target_anchor=anchor(value.target_anchor),
        query_checksum=value.query_checksum,
        entity_types=tuple(value.entity_types),
        relation_types=tuple(value.relation_types),
        direction=value.direction,
    )


def _budget(request: PlanningRequestV1) -> PlanningBudget:
    return PlanningBudget(**request.budget.model_dump())


def _decision(value: PlanningDecision) -> PlanningDecisionV1:
    plan = value.plan
    public_plan = None
    if plan is not None:
        steps = []
        for step in plan.steps:
            limits = {
                "top_k": step.limits.top_k,
                "page_size": step.limits.page_size,
                "max_hops": step.limits.max_hops,
                "max_nodes": step.limits.max_nodes,
                "lineage_limit": step.limits.lineage_limit,
                "lineage_max_edges": step.limits.lineage_max_edges,
                "fan_out": step.limits.fan_out,
            }
            profile = None
            if step.profile:
                profile = ProfileBindingV1(
                    profile_root=step.profile.profile_root,
                    model_id=step.profile.model_id,
                    model_revision=step.profile.model_revision,
                    vocabulary_root=step.profile.vocabulary_root,
                )
            steps.append(
                RetrievalStepV1.model_validate(
                    {
                        "step_id": step.step_id,
                        "ordinal": step.ordinal,
                        "modality": step.modality.value,
                        "necessity": step.necessity.value,
                        "reason_code": step.reason_code,
                        "binding_ref": step.binding_ref,
                        "depends_on": step.depends_on,
                        "input_anchor_kind": step.input_anchor_kind,
                        "input_anchor_id": step.input_anchor_id,
                        "effective_filters": EffectiveFiltersV1.model_validate(
                            step.filters.safe_mapping()
                        ),
                        "output_kind": step.output_kind.value,
                        "limits": StepLimitsV1(
                            **{key: item for key, item in limits.items() if item is not None}
                        ),
                        "timeout_ms": step.timeout_ms,
                        "on_failure": step.on_failure.value,
                        "profile_binding": profile,
                    }
                )
            )
        public_plan = RetrievalPlanV1.model_validate(
            {
                "plan_id": plan.plan_id,
                "fingerprint": plan.fingerprint,
                "rule_set": VersionedRefV1(
                    id=plan.rule_set.id,
                    version=plan.rule_set.version,
                    checksum=plan.rule_set.checksum,
                ),
                "query_kind": plan.query_kind.value,
                "selected_mode": plan.selected_mode,
                "organization_id": plan.organization_id,
                "policy": VersionedRefV1(
                    id=plan.policy.id, version=plan.policy.version, checksum=plan.policy.checksum
                ),
                "bindings": tuple(
                    PlanBindingV1(
                        binding_ref=item.binding_ref,
                        organization_id=item.organization_id,
                        scope_key=item.scope_key,
                        selector_mode=item.selector_mode.value,
                        manifest_id=item.manifest_id,
                        manifest_version=item.manifest_version,
                        manifest_checksum=item.manifest_checksum,
                        receipt_id=item.receipt_id,
                        receipt_checksum=item.receipt_checksum,
                    )
                    for item in plan.bindings
                ),
                "steps": tuple(steps),
                "warning_obligations": plan.warnings,
                "effective_budget": EffectiveBudgetV1(
                    deadline_ms=plan.budget.remaining_deadline_ms,
                    max_steps=plan.budget.max_steps,
                    max_concurrency=plan.budget.max_concurrency,
                ),
            }
        )
    return PlanningDecisionV1.model_validate(
        {
            "request_id": value.request_id,
            "correlation_id": value.correlation_id,
            "status": value.status.value,
            "reason_code": value.reason_code,
            "owner_category": value.owner_category,
            "retryability": value.retryability,
            "safe_diagnostics": dict(value.safe_diagnostics),
            "plan": public_plan,
        }
    )


@dataclass(frozen=True, slots=True)
class RetrievalPlannerFacade:
    current_graph_token_compatible: bool = False

    def plan(self, request: PlanningRequestV1) -> PlanningDecisionV1:
        try:
            policy, authorized, client = authorized_values(
                request.authorization, request.query.client_filters
            )
            context = PlanningContext(
                request_id=request.request_id,
                correlation_id=request.correlation_id,
                organization_id=request.organization_id,
                principal_id=request.authorization.principal_id,
                purpose_code=request.authorization.purpose_code,
                policy=policy,
                query=_query(request),
                authorized_filters=authorized,
                client_filters=client,
                bindings=to_snapshot_bindings(request.organization_id, request.snapshot_bindings),
                capabilities=to_capabilities(
                    request.capabilities,
                    current_graph_token_compatible=self.current_graph_token_compatible,
                ),
                budget=_budget(request),
                rule_set=VersionRef(
                    request.rule_set.id, request.rule_set.version, request.rule_set.checksum
                ),
            )
            return _decision(PlanRetrieval().plan(context))
        except PlannerError as error:
            status = {
                ReasonCode.POLICY_CONTEXT_UNUSABLE: DecisionStatus.POLICY_CONTEXT_UNUSABLE,
                ReasonCode.SNAPSHOT_UNUSABLE: DecisionStatus.SNAPSHOT_UNUSABLE,
                ReasonCode.BUDGET_UNSATISFIABLE: DecisionStatus.BUDGET_UNSATISFIABLE,
                ReasonCode.PROFILE_MISMATCH: DecisionStatus.PROFILE_MISMATCH,
            }.get(error.code, DecisionStatus.UNSUPPORTED_CAPABILITY)
            return _decision(
                PlanningDecision(
                    request_id=request.request_id,
                    correlation_id=request.correlation_id,
                    status=status,
                    reason_code=error.code.value,
                    owner_category=error.owner_category,
                    retryability=error.retryability,
                    safe_diagnostics=(("detail_code", error.code.value),),
                )
            )


def build_retrieval_planner(
    *, current_graph_token_compatible: bool = False
) -> RetrievalPlannerFacade:
    return RetrievalPlannerFacade(current_graph_token_compatible=current_graph_token_compatible)


from .access_policy.composition import AccessPolicyFacade, build_access_policy  # noqa: E402
from .context_evidence_composer.composition import (  # noqa: E402
    ContextEvidenceComposerFacade,
    build_context_evidence_composer,
)
from .graph_retriever.composition import (  # noqa: E402
    GraphRetrieverFacade,
    build_graph_retriever,
)
from .metadata_lineage_retriever.composition import (  # noqa: E402
    MetadataLineageRetrieverFacade,
    build_metadata_lineage_retriever,
)
from .semantic_retriever.composition import (  # noqa: E402
    SemanticRetrieverFacade,
    build_semantic_retriever,
)
from .structured_retriever.composition import (  # noqa: E402
    StructuredRetrieverFacade,
    build_structured_retriever,
)

__all__ = [
    "AccessPolicyFacade",
    "ContextEvidenceComposerFacade",
    "GraphRetrieverFacade",
    "MetadataLineageRetrieverFacade",
    "RetrievalPlannerFacade",
    "SemanticRetrieverFacade",
    "StructuredRetrieverFacade",
    "build_access_policy",
    "build_context_evidence_composer",
    "build_graph_retriever",
    "build_metadata_lineage_retriever",
    "build_retrieval_planner",
    "build_semantic_retriever",
    "build_structured_retriever",
]
