"""Step state machine with bounded leases and fencing."""

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1

from .errors import BudgetExceededError, ConflictError, TransitionError

TERMINAL_STEP_STATES = frozenset(
    {"SUCCEEDED", "SKIPPED", "FAILED", "CANCELLED", "QUARANTINED", "BLOCKED"}
)
_TRANSITIONS = {
    "PENDING": frozenset({"READY", "SKIPPED", "CANCELLED", "BLOCKED"}),
    "READY": frozenset({"DISPATCHED", "CANCELLED", "QUARANTINED", "BLOCKED"}),
    "DISPATCHED": frozenset(
        {
            "RUNNING",
            "WAITING_REVIEW",
            "REWORK_REQUIRED",
            "RETRY_WAIT",
            "SUCCEEDED",
            "FAILED",
            "CANCELLED",
            "QUARANTINED",
            "BLOCKED",
        }
    ),
    "RUNNING": frozenset(
        {
            "WAITING_REVIEW",
            "REWORK_REQUIRED",
            "RETRY_WAIT",
            "SUCCEEDED",
            "FAILED",
            "CANCELLED",
            "QUARANTINED",
            "BLOCKED",
        }
    ),
    "WAITING_REVIEW": frozenset(
        {"RUNNING", "REWORK_REQUIRED", "SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"}
    ),
    "REWORK_REQUIRED": frozenset({"READY", "FAILED", "CANCELLED", "QUARANTINED"}),
    "RETRY_WAIT": frozenset({"READY", "CANCELLED", "FAILED", "QUARANTINED", "BLOCKED"}),
}


@dataclass(frozen=True, slots=True)
class StepRun:
    step_run_id: UUID
    run_id: UUID
    node_key: str
    state: str = "PENDING"
    revision: int = 1
    attempt: int = 0
    fencing_token: int = 0
    semantic_effect_key: str = ""
    lease_owner: str | None = None
    lease_expires_at: datetime | None = None
    checkpoint_reference_id: UUID | None = None
    effect_receipt_id: str | None = None
    output_artifacts: tuple[ImmutableArtifactReferenceV1, ...] = ()
    terminal_reason_code: str | None = None
    blocked_by_step_run_id: UUID | None = None

    def transition(self, next_state: str, *, expected_revision: int) -> "StepRun":
        if expected_revision != self.revision:
            raise ConflictError()
        if next_state not in _TRANSITIONS.get(self.state, frozenset()):
            raise TransitionError()
        return replace(self, state=next_state, revision=self.revision + 1)

    def claim(self, *, owner: str, expires_at: datetime, max_attempts: int) -> "StepRun":
        if self.state not in {"READY", "RETRY_WAIT"}:
            raise TransitionError()
        if self.attempt >= max_attempts:
            raise BudgetExceededError()
        return replace(
            self,
            state="DISPATCHED",
            revision=self.revision + 1,
            attempt=self.attempt + 1,
            fencing_token=self.fencing_token + 1,
            lease_owner=owner,
            lease_expires_at=expires_at,
        )

    def accepts_token(self, token: int) -> bool:
        return token == self.fencing_token and self.state not in TERMINAL_STEP_STATES


__all__ = ["TERMINAL_STEP_STATES", "StepRun"]
