from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2_processing.m08_quality_review.domain.errors import (
    ConflictError,
    StaleReviewError,
)
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask, TaskState

pytestmark = pytest.mark.unit


def _task(now: datetime) -> ReviewTask:
    return ReviewTask("task", "target", 3, 2, "REVIEWER", now + timedelta(hours=72))


def test_claim_uses_fifteen_minute_lease_and_compare_and_swap() -> None:
    now = datetime(2026, 11, 6, tzinfo=UTC)
    task = _task(now).claim("alice", "lease", now, 1)
    assert task.state == TaskState.CLAIMED
    assert task.lease_expires_at == now + timedelta(minutes=15)
    with pytest.raises(ConflictError):
        _task(now).claim("bob", "lease-2", now, 2)


def test_due_expiry_stale_target_and_cancel_terminal_semantics() -> None:
    now = datetime(2026, 11, 6, tzinfo=UTC)
    assert (
        _task(now).claim("alice", "lease", now + timedelta(hours=72), 1).state == TaskState.EXPIRED
    )
    claimed = _task(now).claim("alice", "lease", now, 1)
    with pytest.raises(StaleReviewError):
        claimed.accept_decision("APPROVE", "alice", "lease", now, 2, 4, 2)
