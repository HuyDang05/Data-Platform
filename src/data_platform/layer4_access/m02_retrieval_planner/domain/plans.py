"""Validated retrieval plan and terminal decision aggregates."""

from dataclasses import dataclass
from enum import StrEnum

from .budgets import PlanningBudget
from .steps import RetrievalStep
from .values import QueryKind, QueryMode, SnapshotBinding, VersionRef, validate_bindings


class DecisionStatus(StrEnum):
    PLANNED = "PLANNED"
    NEEDS_DISAMBIGUATION = "NEEDS_DISAMBIGUATION"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    UNSUPPORTED_RELATION_PATH = "UNSUPPORTED_RELATION_PATH"
    PROFILE_MISMATCH = "PROFILE_MISMATCH"
    POLICY_CONTEXT_UNUSABLE = "POLICY_CONTEXT_UNUSABLE"
    SNAPSHOT_UNUSABLE = "SNAPSHOT_UNUSABLE"
    BUDGET_UNSATISFIABLE = "BUDGET_UNSATISFIABLE"


@dataclass(frozen=True, slots=True)
class RetrievalPlan:
    plan_id: str
    fingerprint: str
    rule_set: VersionRef
    query_kind: QueryKind
    selected_mode: str
    organization_id: str
    policy: VersionRef
    bindings: tuple[SnapshotBinding, ...]
    steps: tuple[RetrievalStep, ...]
    warnings: tuple[str, ...]
    budget: PlanningBudget

    def __post_init__(self) -> None:
        if len(self.fingerprint) != 64 or not self.plan_id or not self.steps:
            raise ValueError("plan identity or steps are invalid")
        validate_bindings(self.organization_id, self.bindings)
        binding_refs = {item.binding_ref for item in self.bindings}
        seen: set[str] = set()
        for expected, step in enumerate(self.steps, 1):
            if step.ordinal != expected or step.step_id in seen:
                raise ValueError("steps must have dense ordinals and unique ids")
            if step.binding_ref not in binding_refs or any(
                dep not in seen for dep in step.depends_on
            ):
                raise ValueError("step dependency or binding is invalid")
            seen.add(step.step_id)
        if len(self.steps) > self.budget.max_steps:
            raise ValueError("plan exceeds step budget")


@dataclass(frozen=True, slots=True)
class PlanningDecision:
    request_id: str
    correlation_id: str
    status: DecisionStatus
    reason_code: str
    owner_category: str
    retryability: str
    safe_diagnostics: tuple[tuple[str, str | int | bool | None], ...] = ()
    plan: RetrievalPlan | None = None

    def __post_init__(self) -> None:
        if (self.status == DecisionStatus.PLANNED) != (self.plan is not None):
            raise ValueError("only planned decisions carry a plan")
        if not self.reason_code.startswith("L4-M02-"):
            raise ValueError("decision reason code has wrong owner")


def selected_mode(query_mode: QueryMode, modalities: tuple[str, ...]) -> str:
    if len(modalities) > 1:
        if set(modalities) == {"LEXICAL", "DENSE"}:
            return "HYBRID"
        return "COMPOUND"
    return modalities[0] if modalities else query_mode.value


__all__ = ["DecisionStatus", "PlanningDecision", "RetrievalPlan", "selected_mode"]
