"""Deterministic validate-to-plan application use case."""

from ..domain.canonicalization import fingerprint, stable_plan_id, stable_step_id
from ..domain.errors import PlannerError, ReasonCode
from ..domain.plans import DecisionStatus, PlanningDecision, RetrievalPlan, selected_mode
from ..domain.rules import select_rules
from ..domain.steps import FailureBehavior, Necessity, RetrievalStep
from ..domain.values import validate_bindings
from .ports import PlanningContext

_STATUS = {
    ReasonCode.QUERY_AMBIGUOUS: DecisionStatus.NEEDS_DISAMBIGUATION,
    ReasonCode.UNSUPPORTED_RELATION_PATH: DecisionStatus.UNSUPPORTED_RELATION_PATH,
    ReasonCode.PROFILE_MISMATCH: DecisionStatus.PROFILE_MISMATCH,
    ReasonCode.POLICY_CONTEXT_UNUSABLE: DecisionStatus.POLICY_CONTEXT_UNUSABLE,
    ReasonCode.SNAPSHOT_UNUSABLE: DecisionStatus.SNAPSHOT_UNUSABLE,
    ReasonCode.BUDGET_UNSATISFIABLE: DecisionStatus.BUDGET_UNSATISFIABLE,
}


class PlanRetrieval:
    """Pure planner: it performs no store, network, clock, or random read."""

    def plan(self, context: PlanningContext) -> PlanningDecision:
        try:
            self._validate(context)
            effective = context.authorized_filters.intersect(context.client_filters)
            selection = select_rules(
                context.query, context.bindings, context.capabilities, effective
            )
            modalities = tuple(draft.modality.value for draft in selection.drafts)
            allocations = context.budget.allocate(modalities)
            seed = fingerprint(
                (
                    context.organization_id,
                    context.policy,
                    context.rule_set,
                    context.query,
                    context.bindings,
                    selection.drafts,
                    context.budget,
                )
            )
            steps: list[RetrievalStep] = []
            for ordinal, (draft, timeout_ms) in enumerate(
                zip(selection.drafts, allocations, strict=True), 1
            ):
                step_id = stable_step_id(seed, draft.binding_ref, draft.modality.value, ordinal)
                steps.append(
                    RetrievalStep(
                        step_id=step_id,
                        ordinal=ordinal,
                        modality=draft.modality,
                        necessity=draft.necessity,
                        reason_code=draft.reason_code,
                        binding_ref=draft.binding_ref,
                        depends_on=tuple(
                            steps[item - 1].step_id for item in draft.depends_on_ordinals
                        ),
                        input_anchor_kind=draft.input_anchor_kind,
                        input_anchor_id=draft.input_anchor_id,
                        filters=draft.filters,
                        output_kind=draft.output_kind,
                        limits=draft.limits,
                        timeout_ms=timeout_ms,
                        on_failure=(
                            FailureBehavior.FAIL_PLAN
                            if draft.necessity == Necessity.REQUIRED
                            else FailureBehavior.EMIT_PARTIAL_WARNING
                        ),
                        profile=draft.profile,
                    )
                )
            plan_payload = (
                context.rule_set,
                context.query.kind,
                modalities,
                context.organization_id,
                context.policy,
                context.bindings,
                tuple(steps),
                selection.warnings,
                context.budget,
            )
            plan_fingerprint = fingerprint(plan_payload)
            plan = RetrievalPlan(
                plan_id=stable_plan_id(plan_fingerprint),
                fingerprint=plan_fingerprint,
                rule_set=context.rule_set,
                query_kind=context.query.kind,
                selected_mode=selected_mode(context.query.mode, modalities),
                organization_id=context.organization_id,
                policy=context.policy,
                bindings=context.bindings,
                steps=tuple(steps),
                warnings=selection.warnings,
                budget=context.budget,
            )
            return PlanningDecision(
                request_id=context.request_id,
                correlation_id=context.correlation_id,
                status=DecisionStatus.PLANNED,
                reason_code=ReasonCode.PLANNED.value,
                owner_category="L4_M02",
                retryability="NOT_RETRYABLE",
                plan=plan,
            )
        except PlannerError as error:
            return PlanningDecision(
                request_id=context.request_id,
                correlation_id=context.correlation_id,
                status=_STATUS.get(error.code, DecisionStatus.UNSUPPORTED_CAPABILITY),
                reason_code=error.code.value,
                owner_category=error.owner_category,
                retryability=error.retryability,
                safe_diagnostics=(("detail_code", error.code.value),),
            )

    @staticmethod
    def _validate(context: PlanningContext) -> None:
        if not all(
            (
                context.request_id,
                context.correlation_id,
                context.organization_id,
                context.principal_id,
                context.purpose_code,
            )
        ):
            raise PlannerError(
                ReasonCode.POLICY_CONTEXT_UNUSABLE, "policy context is incomplete", "L4_M08"
            )
        validate_bindings(context.organization_id, context.bindings)
        if len(context.bindings) > context.budget.max_scopes:
            raise PlannerError(ReasonCode.BUDGET_UNSATISFIABLE, "scope count exceeds budget")
        binding_scopes = {item.scope_key for item in context.bindings}
        if context.authorized_filters.scope_keys and not binding_scopes.issubset(
            context.authorized_filters.scope_keys
        ):
            raise PlannerError(
                ReasonCode.POLICY_CONTEXT_UNUSABLE, "binding scope is not authorized", "L4_M08"
            )


__all__ = ["PlanRetrieval"]
