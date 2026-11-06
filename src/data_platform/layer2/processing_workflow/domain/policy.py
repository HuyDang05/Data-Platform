"""Versioned, immutable orchestration policy values."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Literal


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
    semantic_dependency_profile: Literal["M04_ONLY", "M04_AND_M05"] = "M04_AND_M05"

    def __post_init__(self) -> None:
        if self.max_attempts_per_step < 1 or self.max_total_attempts < 1:
            raise ValueError("attempt budgets must be positive")
        if self.deadline.total_seconds() <= 0 or self.lease_interval.total_seconds() <= 0:
            raise ValueError("time budgets must be positive")
        if (
            self.enable_m06
            and self.semantic_dependency_profile == "M04_AND_M05"
            and not self.enable_m05
        ):
            raise ValueError("M04_AND_M05 semantic profile requires M05")


__all__ = ["WorkflowPolicy"]
