"""Monotonic in-memory query attempt lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import InvariantViolation


class AttemptState(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    PRINCIPAL_VERIFIED = "PRINCIPAL_VERIFIED"
    PRE_AUTHORIZED = "PRE_AUTHORIZED"
    SNAPSHOTS_PINNED = "SNAPSHOTS_PINNED"
    PLANNED = "PLANNED"
    EXECUTING = "EXECUTING"
    COMPOSED = "COMPOSED"
    POST_AUTHORIZED = "POST_AUTHORIZED"
    REVALIDATED = "REVALIDATED"
    AUDIT_ACKNOWLEDGED = "AUDIT_ACKNOWLEDGED"
    RELEASED = "RELEASED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    CANCELLED = "CANCELLED"


_FLOW = tuple(AttemptState)[0:12]
_TERMINAL = {
    AttemptState.RELEASED,
    AttemptState.REJECTED,
    AttemptState.FAILED,
    AttemptState.DEADLINE_EXCEEDED,
    AttemptState.CANCELLED,
}


@dataclass(frozen=True, slots=True)
class QueryAttempt:
    attempt_id: str
    state: AttemptState = AttemptState.RECEIVED

    def advance(self, target: AttemptState) -> QueryAttempt:
        if self.state in _TERMINAL:
            raise InvariantViolation("terminal attempt cannot transition")
        if target in _TERMINAL:
            return replace(self, state=target)
        if _FLOW.index(target) != _FLOW.index(self.state) + 1:
            raise InvariantViolation("attempt transition is not monotonic")
        return replace(self, state=target)


__all__ = ["AttemptState", "QueryAttempt"]
