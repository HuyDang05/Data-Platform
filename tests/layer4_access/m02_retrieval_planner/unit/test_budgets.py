import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.budgets import PlanningBudget
from data_platform.layer4_access.m02_retrieval_planner.domain.errors import PlannerError


def test_deadline_allocation_is_deterministic_and_bounded() -> None:
    budget = PlanningBudget(remaining_deadline_ms=1000)
    assert budget.allocate(("STRUCTURED", "GRAPH")) == budget.allocate(("STRUCTURED", "GRAPH"))
    assert sum(budget.allocate(("STRUCTURED", "GRAPH"))) <= 1000


@pytest.mark.parametrize(
    "field,value",
    [
        ("max_scopes", 5),
        ("max_steps", 17),
        ("top_k", 21),
        ("max_hops", 4),
        ("predecessor_fan_out", 21),
    ],
)
def test_v1_caps_fail_closed(field: str, value: int) -> None:
    with pytest.raises(PlannerError):
        PlanningBudget(remaining_deadline_ms=1000, **{field: value})


def test_impossible_deadline_fails() -> None:
    with pytest.raises(PlannerError):
        PlanningBudget(remaining_deadline_ms=1).allocate(("DENSE",))


def test_floor_division_remainder_is_slack_not_an_impossible_allocation() -> None:
    # 28 879 ms over weights 1,2,1,2 floors to 28 878 ms: one millisecond of slack.
    allocations = PlanningBudget(remaining_deadline_ms=28_879).allocate(
        ("STRUCTURED", "LINEAGE", "STRUCTURED", "LINEAGE")
    )
    assert sum(allocations) <= 28_879
    assert allocations == (4813, 9626, 4813, 9626)
