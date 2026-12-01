from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer3_storage.m04_metadata_lineage.domain.checkpoints import (
    LeaseFence,
    PageCheckpoint,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.errors import StaleFenceError
from data_platform.layer3_storage.m04_metadata_lineage.domain.jobs import Job, JobState

NOW = datetime(2026, 11, 20, tzinfo=UTC)
H = "a" * 64


def test_job_retry_and_legal_transitions() -> None:
    job = Job.new("job-1", "org-a", "manifest-1", 1, H)
    running = job.transition(JobState.RUNNING, NOW)
    retryable = running.transition(JobState.FAILED_RETRYABLE, NOW)
    assert retryable.transition(JobState.PENDING, NOW).attempt == 1
    with pytest.raises(ValueError, match="ILLEGAL_JOB_TRANSITION"):
        job.transition(JobState.COMPLETED, NOW)


def test_page_seven_resume_and_stale_fence_rejected() -> None:
    first = LeaseFence.acquire(None, "worker-a", NOW, timedelta(seconds=30))
    checkpoint = PageCheckpoint.record(None, 7, H, 700, H, first, NOW)
    assert checkpoint.next_page == 8
    successor = LeaseFence.acquire(
        first, "worker-b", NOW + timedelta(seconds=31), timedelta(seconds=30)
    )
    with pytest.raises(StaleFenceError):
        PageCheckpoint.record(
            checkpoint, 8, H, 800, H, first, NOW + timedelta(seconds=32), current_lease=successor
        )
