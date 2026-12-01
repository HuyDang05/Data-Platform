import pytest

from data_platform.layer2_processing.m05_entity_resolution.application.commands import ApplyReview
from data_platform.layer2_processing.m05_entity_resolution.domain import review_binding


def test_review_is_exactly_bound_and_cannot_override_fatal_conflict() -> None:
    binding = review_binding("c", 2, ("b", "a"), "f", "x", "t")
    assert binding == review_binding("c", 2, ("a", "b"), "f", "x", "t")
    apply = ApplyReview()
    assert apply(binding, {"binding": binding, "outcome": "REJECT_LINK"}) == "REJECT_LINK"
    with pytest.raises(ValueError):
        apply(binding, {"binding": "stale", "outcome": "APPROVE_LINK"})
    with pytest.raises(ValueError):
        apply(binding, {"binding": binding, "outcome": "APPROVE_LINK"}, fatal_conflict=True)
