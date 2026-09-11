"""Bounded deadline materialization for startup and status reads."""

from __future__ import annotations

from datetime import timedelta

from data_platform.foundation.application.ports.smoke import SmokeRepository
from data_platform.shared.kernel.clock import Clock


class ReconcileExpiredSmokeRuns:
    """Materialize a small expired batch without replay or scheduler behavior."""

    def __init__(
        self,
        repository: SmokeRepository,
        clock: Clock,
        *,
        retention_hours: float,
        batch_limit: int = 100,
    ) -> None:
        if not 1 <= batch_limit <= 100:
            raise ValueError("reconciliation batch must be between one and 100")
        self._repository = repository
        self._clock = clock
        self._retention = timedelta(hours=retention_hours)
        self._batch_limit = batch_limit

    def execute(self) -> int:
        now = self._clock.now()
        return self._repository.reconcile_expired(
            now=now,
            retained_until=now + self._retention,
            limit=self._batch_limit,
        )
