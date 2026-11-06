from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2.quality_review.domain.errors import StaleReviewError
from data_platform.layer2.quality_review.domain.reviews import ReviewTask, TaskState
from data_platform.layer2.quality_review.infrastructure.recovery import expire_task

pytestmark = pytest.mark.integration


def test_injected_clock_expires_lease_without_sleep_and_reopens_task() -> None:
    now = datetime(2026, 11, 6, tzinfo=UTC)
    claimed = ReviewTask("t", "x", 1, 1, "R", now + timedelta(hours=2)).claim(
        "alice", "lease", now, 1
    )
    reopened = expire_task(claimed, now + timedelta(minutes=15))
    assert reopened.state == TaskState.OPEN
    with pytest.raises(StaleReviewError):
        claimed.renew("alice", "lease", now + timedelta(minutes=15), 2)
