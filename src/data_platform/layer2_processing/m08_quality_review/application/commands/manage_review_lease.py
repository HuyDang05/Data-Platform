from datetime import datetime

from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask


def claim(
    task: ReviewTask, claimant: str, lease_id: str, now: datetime, version: int
) -> ReviewTask:
    return task.claim(claimant, lease_id, now, version)


def renew(
    task: ReviewTask, claimant: str, lease_id: str, now: datetime, version: int
) -> ReviewTask:
    return task.renew(claimant, lease_id, now, version)


def release(task: ReviewTask, claimant: str, lease_id: str, version: int) -> ReviewTask:
    return task.release(claimant, lease_id, version)


__all__ = ["claim", "release", "renew"]
