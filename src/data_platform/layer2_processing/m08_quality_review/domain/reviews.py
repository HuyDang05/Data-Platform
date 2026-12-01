"""Review task and lease state machine."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal

from .errors import ConflictError, StaleReviewError


class TaskState(StrEnum):
    OPEN = "OPEN"
    CLAIMED = "CLAIMED"
    APPROVED = "APPROVED"
    EDITED = "EDITED"
    REJECTED = "REJECTED"
    REWORK_REQUESTED = "REWORK_REQUESTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    STALE = "STALE"


TERMINAL = frozenset(
    {
        TaskState.APPROVED,
        TaskState.EDITED,
        TaskState.REJECTED,
        TaskState.REWORK_REQUESTED,
        TaskState.EXPIRED,
        TaskState.CANCELLED,
        TaskState.STALE,
    }
)


@dataclass(frozen=True, slots=True)
class ReviewTask:
    task_id: str
    target_id: str
    target_version: int
    generation: int
    required_role: str
    due_at: datetime
    version: int = 1
    state: TaskState = TaskState.OPEN
    claimant_id: str | None = None
    lease_id: str | None = None
    lease_expires_at: datetime | None = None
    owner_module: Literal["L2-M05", "L2-M06", "L2-M07"] = "L2-M05"
    target_checksum: str = "0" * 64
    root_run_id: str = "unbound-run"
    cancellation_fence: int = 1
    root_target_id: str | None = None

    def claim(
        self, claimant: str, lease_id: str, now: datetime, expected_version: int
    ) -> "ReviewTask":
        if expected_version != self.version:
            raise ConflictError("task version conflict")
        if now >= self.due_at:
            return replace(self, state=TaskState.EXPIRED, version=self.version + 1)
        if self.state != TaskState.OPEN:
            raise ConflictError("task is not open")
        return replace(
            self,
            state=TaskState.CLAIMED,
            claimant_id=claimant,
            lease_id=lease_id,
            lease_expires_at=min(now + timedelta(minutes=15), self.due_at),
            version=self.version + 1,
        )

    def renew(
        self, claimant: str, lease_id: str, now: datetime, expected_version: int
    ) -> "ReviewTask":
        if expected_version != self.version or self.state != TaskState.CLAIMED:
            raise ConflictError("task version/state conflict")
        if (
            claimant != self.claimant_id
            or lease_id != self.lease_id
            or self.lease_expires_at is None
            or now >= self.lease_expires_at
        ):
            raise StaleReviewError("lease is stale")
        return replace(
            self,
            lease_expires_at=min(now + timedelta(minutes=15), self.due_at),
            version=self.version + 1,
        )

    def release(self, claimant: str, lease_id: str, expected_version: int) -> "ReviewTask":
        if (
            expected_version != self.version
            or claimant != self.claimant_id
            or lease_id != self.lease_id
        ):
            raise ConflictError("lease binding conflict")
        return replace(
            self,
            state=TaskState.OPEN,
            claimant_id=None,
            lease_id=None,
            lease_expires_at=None,
            version=self.version + 1,
        )

    def accept_decision(
        self,
        action: str,
        claimant: str,
        lease_id: str,
        now: datetime,
        expected_version: int,
        expected_target_version: int,
        expected_generation: int,
    ) -> "ReviewTask":
        if (
            expected_version != self.version
            or expected_target_version != self.target_version
            or expected_generation != self.generation
        ):
            raise StaleReviewError("task or target is stale")
        if (
            self.state != TaskState.CLAIMED
            or claimant != self.claimant_id
            or lease_id != self.lease_id
            or self.lease_expires_at is None
            or now >= self.lease_expires_at
        ):
            raise StaleReviewError("active claimant lease required")
        mapping = {
            "APPROVE": TaskState.APPROVED,
            "EDIT": TaskState.EDITED,
            "REJECT": TaskState.REJECTED,
            "REWORK": TaskState.REWORK_REQUESTED,
        }
        return replace(self, state=mapping[action], version=self.version + 1)


__all__ = ["TERMINAL", "ReviewTask", "TaskState"]
