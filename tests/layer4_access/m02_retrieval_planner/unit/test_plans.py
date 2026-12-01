import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.budgets import PlanningBudget
from data_platform.layer4_access.m02_retrieval_planner.domain.filters import FilterSet
from data_platform.layer4_access.m02_retrieval_planner.domain.plans import RetrievalPlan
from data_platform.layer4_access.m02_retrieval_planner.domain.steps import (
    FailureBehavior,
    Necessity,
    OutputKind,
    RetrievalStep,
    StepLimits,
    StepModality,
)
from data_platform.layer4_access.m02_retrieval_planner.domain.values import (
    QueryKind,
    SelectorMode,
    SnapshotBinding,
    VersionRef,
)


def test_plan_rejects_orphan_dependency() -> None:
    binding = SnapshotBinding(
        "b", "o", "s", SelectorMode.CURRENT, "m", 1, "a" * 64, "r", "b" * 64, "h"
    )
    step = RetrievalStep(
        "s1",
        1,
        StepModality.STRUCTURED,
        Necessity.REQUIRED,
        "exact",
        "b",
        ("missing",),
        "ORDER",
        "id",
        FilterSet(),
        OutputKind.ENTITY_REF,
        StepLimits(page_size=1),
        25,
        FailureBehavior.FAIL_PLAN,
    )
    with pytest.raises(ValueError):
        RetrievalPlan(
            "p",
            "a" * 64,
            VersionRef("r", 1, "a" * 64),
            QueryKind.EXACT_ENTITY,
            "STRUCTURED",
            "o",
            VersionRef("p", 1, "a" * 64),
            (binding,),
            (step,),
            (),
            PlanningBudget(100),
        )
