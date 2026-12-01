"""Finite immutable values and exact selector bindings."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.bindings import SnapshotBinding
from data_platform.layer4_access.m05_graph_retriever.domain.values import (
    ExecutionBudget,
    SelectorMode,
)
from tests.layer4_access.support.graph_retriever_support import binding


@pytest.mark.unit
def test_current_and_pinned_bindings_require_disjoint_authority() -> None:
    assert binding().mode is SelectorMode.CURRENT
    assert binding(mode=SelectorMode.PINNED_MANIFEST).historical_access_reason
    with pytest.raises(ValueError, match="CURRENT requires"):
        SnapshotBinding(SelectorMode.CURRENT, "b", "org", "scope", "manifest", 1, "a" * 64)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("args", "message"),
    [((0, 1, 10, 1, 0), "max_depth"), ((1, 101, 10, 1, 0), "limit"), ((1, 1, 9, 1, 0), "timeout")],
)
def test_budget_bounds(args: tuple[int, int, int, int, int], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ExecutionBudget(*args)
