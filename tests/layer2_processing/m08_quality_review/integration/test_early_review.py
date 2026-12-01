import pytest

from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet

pytestmark = pytest.mark.integration


def test_early_owner_review_does_not_wait_on_its_own_quality_evaluation() -> None:
    wait = WaitSet("w", 1, frozenset(), frozenset(), frozenset({"quality-next"}))
    assert wait.reevaluation_ready
