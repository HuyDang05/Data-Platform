from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2_processing.m08_quality_review.domain.errors import StaleReviewError
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask, TaskState

pytestmark = pytest.mark.integration


def test_competing_reviewer_version_fence_accepts_one_terminal_decision() -> None:
    now = datetime(2026, 11, 6, tzinfo=UTC)
    claimed = ReviewTask("t", "target", 1, 1, "REVIEWER", now + timedelta(hours=1)).claim(
        "alice", "lease", now, 1
    )
    accepted = claimed.accept_decision("APPROVE", "alice", "lease", now, 2, 1, 1)
    assert accepted.state == TaskState.APPROVED
    with pytest.raises(StaleReviewError):
        claimed.accept_decision("REJECT", "bob", "other", now, 2, 1, 1)
