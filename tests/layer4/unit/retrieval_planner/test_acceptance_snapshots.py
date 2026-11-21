# ruff: noqa: ANN001

import pytest

from data_platform.layer4.retrieval_planner.adapters import to_snapshot_bindings
from data_platform.layer4.retrieval_planner.domain.errors import PlannerError


def test_two_pins_remain_pinned_and_rejected_pin_has_no_current_fallback(request_factory) -> None:
    request = request_factory(scopes=("one", "two"), selector_mode="PINNED_MANIFEST")
    assert {
        item.selector_mode.value
        for item in to_snapshot_bindings("org-1", request.snapshot_bindings)
    } == {"PINNED_MANIFEST"}
    corrupt = request.snapshot_bindings[0].model_copy(update={"receipt_checksum": "bad"})
    with pytest.raises(PlannerError):
        to_snapshot_bindings("org-1", (corrupt,))
