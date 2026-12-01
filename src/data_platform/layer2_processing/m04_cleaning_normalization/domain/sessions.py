"""Normalization session lifecycle and fencing."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class SessionState(StrEnum):
    RECEIVED = "RECEIVED"
    RESOLVING_INPUT = "RESOLVING_INPUT"
    NORMALIZING = "NORMALIZING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    SEALING = "SEALING"
    RETRY_WAIT = "RETRY_WAIT"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    QUARANTINED = "QUARANTINED"


_TRANSITIONS = {
    SessionState.RECEIVED: {SessionState.RESOLVING_INPUT},
    SessionState.RESOLVING_INPUT: {
        SessionState.NORMALIZING,
        SessionState.QUARANTINED,
        SessionState.FAILED,
    },
    SessionState.NORMALIZING: {
        SessionState.NORMALIZING,
        SessionState.SEALING,
        SessionState.REVIEW_REQUIRED,
        SessionState.RETRY_WAIT,
        SessionState.FAILED,
    },
    SessionState.REVIEW_REQUIRED: {SessionState.SEALING, SessionState.FAILED},
    SessionState.SEALING: {SessionState.SUCCEEDED, SessionState.RETRY_WAIT, SessionState.FAILED},
    SessionState.RETRY_WAIT: {
        SessionState.RESOLVING_INPUT,
        SessionState.NORMALIZING,
        SessionState.SEALING,
        SessionState.FAILED,
    },
}


@dataclass(frozen=True, slots=True)
class NormalizationSession:
    organization_id: str
    session_id: UUID
    semantic_effect_key: str
    state: SessionState
    fencing_token: int
    revision: int
    deadline_at: datetime
    checkpoint_id: UUID | None = None
    output_id: str | None = None

    def transition(self, state: SessionState, *, fence: int) -> "NormalizationSession":
        if fence != self.fencing_token:
            raise ValueError("stale fencing token")
        if state not in _TRANSITIONS.get(self.state, set()):
            raise ValueError(f"invalid transition {self.state}->{state}")
        return replace(self, state=state, revision=self.revision + 1)


__all__ = ["NormalizationSession", "SessionState"]
