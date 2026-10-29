"""Fenced ingestion-session state machine."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from .errors import ConcurrencyError, TransitionError

TERMINAL_STATES = frozenset({"SUCCEEDED", "FAILED", "QUARANTINED", "REFERENCE_INACTIVE"})
TRANSITIONS = {
    "RECEIVED": frozenset({"VALIDATING"}),
    "VALIDATING": frozenset({"READING", "QUARANTINED", "FAILED", "REFERENCE_INACTIVE"}),
    "READING": frozenset(
        {"COMMITTING", "RETRY_WAIT", "QUARANTINED", "FAILED", "REFERENCE_INACTIVE"}
    ),
    "COMMITTING": frozenset({"READING", "SUCCEEDED", "RETRY_WAIT", "QUARANTINED", "FAILED"}),
    "RETRY_WAIT": frozenset({"READING", "FAILED", "REFERENCE_INACTIVE"}),
}


@dataclass(frozen=True, slots=True)
class IngestionSession:
    organization_id: str
    session_id: UUID
    run_id: UUID
    step_run_id: UUID
    snapshot_id: UUID
    command_id: UUID
    semantic_effect_key: str
    source_binding_digest: str
    read_policy_version: str
    ordering_version: str
    bson_format_version: str
    deadline_at: datetime
    state: str = "RECEIVED"
    current_fencing_token: int = 1
    current_checkpoint_sequence: int = 0
    revision: int = 1
    terminal_at: datetime | None = None

    def transition(
        self,
        next_state: str,
        *,
        expected_revision: int,
        fencing_token: int,
        now: datetime,
    ) -> IngestionSession:
        if expected_revision != self.revision or fencing_token != self.current_fencing_token:
            raise ConcurrencyError()
        if next_state not in TRANSITIONS.get(self.state, frozenset()):
            raise TransitionError()
        return replace(
            self,
            state=next_state,
            revision=self.revision + 1,
            terminal_at=now if next_state in TERMINAL_STATES else None,
        )

    def accept_fence(self, token: int, *, expected_revision: int) -> IngestionSession:
        if expected_revision != self.revision or token < self.current_fencing_token:
            raise ConcurrencyError()
        if self.state in TERMINAL_STATES:
            return self
        return replace(self, current_fencing_token=token, revision=self.revision + 1)

    def advance_checkpoint(self, sequence: int, *, expected_revision: int) -> IngestionSession:
        if expected_revision != self.revision or sequence != self.current_checkpoint_sequence + 1:
            raise ConcurrencyError()
        return replace(self, current_checkpoint_sequence=sequence, revision=self.revision + 1)


__all__ = ["TERMINAL_STATES", "TRANSITIONS", "IngestionSession"]
