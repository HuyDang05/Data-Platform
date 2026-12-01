import pytest

from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet, WaitStatus

pytestmark = pytest.mark.unit


def test_typed_blockers_prevent_quality_self_deadlock() -> None:
    wait = WaitSet("w", 1, frozenset({"human"}), frozenset({"owner"}), frozenset({"quality"}))
    assert not wait.reevaluation_ready
    ready = wait.close("HUMAN", "human").close("OWNER", "owner")
    assert ready.reevaluation_ready
    assert ready.status == WaitStatus.OPEN
    assert ready.close("QUALITY", "quality").status == WaitStatus.RESOLVED
