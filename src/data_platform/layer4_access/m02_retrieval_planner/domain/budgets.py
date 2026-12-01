"""Finite planner limits and deterministic deadline allocation."""

from dataclasses import dataclass

from .errors import PlannerError, ReasonCode

MAX_SCOPES = 4
MAX_STEPS = 16
MAX_DEPENDENCIES = 4
MAX_CONCURRENCY = 4
MAX_TOP_K = 20
MAX_PAGE_SIZE = 100
MAX_HOPS = 3
MAX_NODES = 100
MAX_LINEAGE_LIMIT = 100
MAX_LINEAGE_EDGES = 12
MAX_FAN_OUT = 20

_WEIGHTS = {"STRUCTURED": 1, "LEXICAL": 2, "DENSE": 3, "GRAPH": 3, "LINEAGE": 2}
_MINIMUM_MS = {"STRUCTURED": 25, "LEXICAL": 50, "DENSE": 75, "GRAPH": 75, "LINEAGE": 50}


@dataclass(frozen=True, slots=True)
class PlanningBudget:
    remaining_deadline_ms: int
    max_scopes: int = MAX_SCOPES
    max_steps: int = MAX_STEPS
    max_dependencies_per_step: int = MAX_DEPENDENCIES
    max_concurrency: int = MAX_CONCURRENCY
    top_k: int = MAX_TOP_K
    page_size: int = MAX_PAGE_SIZE
    max_hops: int = MAX_HOPS
    max_nodes: int = MAX_NODES
    lineage_limit: int = MAX_LINEAGE_LIMIT
    lineage_max_edges: int = MAX_LINEAGE_EDGES
    predecessor_fan_out: int = MAX_FAN_OUT

    def __post_init__(self) -> None:
        ranges = (
            (self.remaining_deadline_ms, 1, 2**31 - 1),
            (self.max_scopes, 1, MAX_SCOPES),
            (self.max_steps, 1, MAX_STEPS),
            (self.max_dependencies_per_step, 0, MAX_DEPENDENCIES),
            (self.max_concurrency, 1, MAX_CONCURRENCY),
            (self.top_k, 1, MAX_TOP_K),
            (self.page_size, 1, MAX_PAGE_SIZE),
            (self.max_hops, 1, MAX_HOPS),
            (self.max_nodes, 1, MAX_NODES),
            (self.lineage_limit, 1, MAX_LINEAGE_LIMIT),
            (self.lineage_max_edges, 1, MAX_LINEAGE_EDGES),
            (self.predecessor_fan_out, 1, MAX_FAN_OUT),
        )
        if any(not low <= value <= high for value, low, high in ranges):
            raise PlannerError(ReasonCode.BUDGET_UNSATISFIABLE, "planning budget exceeds V1 limits")

    def allocate(self, modalities: tuple[str, ...]) -> tuple[int, ...]:
        if not modalities or len(modalities) > self.max_steps:
            raise PlannerError(ReasonCode.BUDGET_UNSATISFIABLE, "step count does not fit budget")
        minimum = sum(_MINIMUM_MS[item] for item in modalities)
        if self.remaining_deadline_ms < minimum:
            raise PlannerError(
                ReasonCode.BUDGET_UNSATISFIABLE, "deadline cannot fund required steps"
            )
        weights = [_WEIGHTS[item] for item in modalities]
        total = sum(weights)
        allocations = [
            max(_MINIMUM_MS[item], self.remaining_deadline_ms * weight // total)
            for item, weight in zip(modalities, weights, strict=True)
        ]
        overflow = sum(allocations) - self.remaining_deadline_ms
        for index in range(len(allocations) - 1, -1, -1):
            if overflow <= 0:
                break
            reducible = allocations[index] - _MINIMUM_MS[modalities[index]]
            delta = min(reducible, overflow)
            allocations[index] -= delta
            overflow -= delta
        # Floor division leaves an unallocated remainder (negative overflow): that is slack, not
        # an impossible allocation. Only a positive residual overflow cannot be funded.
        if overflow > 0:
            raise PlannerError(ReasonCode.BUDGET_UNSATISFIABLE, "deadline allocation is impossible")
        return tuple(allocations)


__all__ = ["PlanningBudget"]
