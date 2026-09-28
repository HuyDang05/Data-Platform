"""In-memory F008 intake counters. Thresholds are not a P1 gate."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class IntakeMetrics:
    received: int = 0
    accepted: int = 0
    deduplicated: int = 0
    blocked: int = 0
    failed: int = 0
    rejected: int = 0
    retry_exhausted: int = 0
    queued_runs: int = 0

    def as_dict(self) -> dict[str, int]:
        return {str(key): int(value) for key, value in asdict(self).items()}
