# ruff: noqa: ANN001

import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.errors import PlannerError
from data_platform.layer4_access.m02_retrieval_planner.infrastructure.snapshot_context import (
    to_snapshot_bindings,
)


def test_current_requires_head_and_pinned_never_falls_back(request_factory) -> None:
    current = request_factory().snapshot_bindings[0].model_copy(update={"head_token": None})
    with pytest.raises(PlannerError):
        to_snapshot_bindings("org-1", (current,))
    pinned = request_factory(selector_mode="PINNED_MANIFEST").snapshot_bindings
    assert to_snapshot_bindings("org-1", pinned)[0].selector_mode.value == "PINNED_MANIFEST"


def test_two_scope_bindings_remain_exact_and_sorted(request_factory) -> None:
    request = request_factory(scopes=("z", "a"))
    assert [
        item.scope_key for item in to_snapshot_bindings("org-1", request.snapshot_bindings)
    ] == ["a", "z"]
