"""Versioned, immutable orchestration policy values."""

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True, slots=True)
class WorkflowPolicy:
    policy_id: str
    version: str
    checksum: str
    deadline: timedelta
    lease_interval: timedelta
    max_attempts_per_step: int
    max_total_attempts: int
    enable_m05: bool = True
    enable_m06: bool = False
    enable_m07: bool = False
    enable_m08: bool = False

    def __post_init__(self) -> None:
        if self.max_attempts_per_step < 1 or self.max_total_attempts < 1:
            raise ValueError("attempt budgets must be positive")
        if self.deadline.total_seconds() <= 0 or self.lease_interval.total_seconds() <= 0:
            raise ValueError("time budgets must be positive")


__all__ = ["WorkflowPolicy"]
