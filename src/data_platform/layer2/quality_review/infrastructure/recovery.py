from datetime import datetime

from data_platform.layer2.quality_review.domain.publication import PublicationIntent
from data_platform.layer2.quality_review.domain.reviews import ReviewTask, TaskState


def expire_task(task: ReviewTask, now: datetime) -> ReviewTask:
    if task.state == TaskState.CLAIMED and task.lease_expires_at and now >= task.lease_expires_at:
        return task.release(task.claimant_id or "", task.lease_id or "", task.version)
    return task


def retry_publication(intent: PublicationIntent, now: datetime) -> PublicationIntent:
    return intent.retry(now)


__all__ = ["expire_task", "retry_publication"]
