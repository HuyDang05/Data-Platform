from datetime import datetime, timedelta

from ...domain.checkpoints import LeaseFence
from ...domain.jobs import Job
from ...ports.persistence import CatalogRepository


class ClaimJob:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self, owner: str, now: datetime, duration: timedelta
    ) -> tuple[Job, LeaseFence] | None:
        if duration <= timedelta(0):
            raise ValueError("LEASE_DURATION_MUST_BE_POSITIVE")
        return self._repository.claim_job(owner, now, duration)


__all__ = ["ClaimJob"]
