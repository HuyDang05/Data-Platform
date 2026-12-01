"""Processing run state machine and replay lineage."""

from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID

from .errors import ConflictError, TransitionError

TERMINAL_RUN_STATES = frozenset({"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"})
_TRANSITIONS = {
    "PLANNED": frozenset({"RUNNING", "CANCEL_REQUESTED", "QUARANTINED"}),
    "RUNNING": frozenset(
        {"PAUSE_REQUESTED", "CANCEL_REQUESTED", "SUCCEEDED", "FAILED", "QUARANTINED"}
    ),
    "PAUSE_REQUESTED": frozenset({"PAUSED", "CANCEL_REQUESTED", "FAILED", "QUARANTINED"}),
    "PAUSED": frozenset({"RUNNING", "CANCEL_REQUESTED", "FAILED", "QUARANTINED"}),
    "CANCEL_REQUESTED": frozenset({"CANCELLED", "FAILED", "QUARANTINED"}),
}


@dataclass(frozen=True, slots=True)
class ProcessingRun:
    run_id: UUID
    organization_id: str
    semantic_intake_key: str
    snapshot_id: UUID
    snapshot_checksum: str
    state: str
    revision: int
    root_run_id: UUID
    replay_of_run_id: UUID | None
    deadline_at: datetime
    attempts_consumed: int = 0
    correlation_id: UUID = field(default_factory=lambda: UUID(int=0))
    causation_id: UUID | None = None

    def transition(self, next_state: str, *, expected_revision: int) -> "ProcessingRun":
        if expected_revision != self.revision:
            raise ConflictError()
        if next_state not in _TRANSITIONS.get(self.state, frozenset()):
            raise TransitionError()
        return replace(self, state=next_state, revision=self.revision + 1)

    def replay(
        self,
        new_run_id: UUID,
        *,
        expected_revision: int,
        deadline_at: datetime,
    ) -> "ProcessingRun":
        if expected_revision != self.revision:
            raise ConflictError()
        if self.state not in TERMINAL_RUN_STATES:
            raise TransitionError("L2-M01-REPLAY-NONTERMINAL")
        return replace(
            self,
            run_id=new_run_id,
            root_run_id=self.root_run_id,
            replay_of_run_id=self.run_id,
            state="PLANNED",
            revision=1,
            attempts_consumed=0,
            deadline_at=deadline_at,
        )


__all__ = ["TERMINAL_RUN_STATES", "ProcessingRun"]
