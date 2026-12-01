"""No-I/O application boundary for retrieval planning."""

from dataclasses import dataclass
from typing import Protocol

from ..domain.budgets import PlanningBudget
from ..domain.capabilities import Capability
from ..domain.filters import FilterSet
from ..domain.plans import PlanningDecision
from ..domain.values import QuerySemantics, SnapshotBinding, VersionRef


@dataclass(frozen=True, slots=True)
class PlanningContext:
    request_id: str
    correlation_id: str
    organization_id: str
    principal_id: str
    purpose_code: str
    policy: VersionRef
    query: QuerySemantics
    authorized_filters: FilterSet
    client_filters: FilterSet
    bindings: tuple[SnapshotBinding, ...]
    capabilities: tuple[Capability, ...]
    budget: PlanningBudget
    rule_set: VersionRef


class RetrievalPlanner(Protocol):
    def plan(self, context: PlanningContext) -> PlanningDecision: ...


__all__ = ["PlanningContext", "RetrievalPlanner"]
