"""Lease recovery adapter with a bounded scan size."""

from datetime import datetime
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.application import RecoverLeases


class LeaseRecoveryScanner:
    def __init__(self, recover: RecoverLeases) -> None:
        self._recover = recover

    def scan(
        self, organization_id: str, run_ids: tuple[UUID, ...], *, now: datetime, limit: int = 100
    ) -> int:
        return sum(
            self._recover(organization_id, run_id, now=now)
            for run_id in run_ids[: max(1, min(limit, 200))]
        )


__all__ = ["LeaseRecoveryScanner"]
