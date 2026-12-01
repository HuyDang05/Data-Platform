"""Fenced extraction-session state machine."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal
from uuid import UUID

SessionState = Literal[
    "ACCEPTED",
    "MATERIALIZING",
    "PARSING",
    "SEALING",
    "SUCCEEDED",
    "RETRYABLE_FAILED",
    "NON_RETRYABLE_FAILED",
    "REFERENCE_REVOKED",
]

_TRANSITIONS: dict[str, frozenset[str]] = {
    "ACCEPTED": frozenset({"MATERIALIZING", "NON_RETRYABLE_FAILED", "REFERENCE_REVOKED"}),
    "MATERIALIZING": frozenset(
        {"PARSING", "RETRYABLE_FAILED", "NON_RETRYABLE_FAILED", "REFERENCE_REVOKED"}
    ),
    "PARSING": frozenset(
        {"SEALING", "RETRYABLE_FAILED", "NON_RETRYABLE_FAILED", "REFERENCE_REVOKED"}
    ),
    "SEALING": frozenset({"SUCCEEDED", "RETRYABLE_FAILED", "NON_RETRYABLE_FAILED"}),
    "RETRYABLE_FAILED": frozenset({"MATERIALIZING", "PARSING", "SEALING"}),
    "SUCCEEDED": frozenset(),
    "NON_RETRYABLE_FAILED": frozenset(),
    "REFERENCE_REVOKED": frozenset(),
}


@dataclass(frozen=True, slots=True)
class ExtractionSession:
    session_id: UUID
    organization_id: str
    semantic_effect_key: str
    state: SessionState
    revision: int
    fencing_token: int
    attempt: int
    max_attempts: int
    deadline_at: datetime
    checkpoint_reference_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.revision < 1 or self.fencing_token < 1 or self.attempt < 1:
            raise ValueError("session counters must be positive")
        if self.max_attempts < self.attempt:
            raise ValueError("attempt exceeds retry budget")
        if self.deadline_at.tzinfo is None or self.deadline_at.utcoffset() is None:
            raise ValueError("session deadline must be timezone-aware")

    def transition(
        self,
        state: SessionState,
        *,
        now: datetime,
        fencing_token: int,
        checkpoint_reference_id: UUID | None = None,
    ) -> ExtractionSession:
        if now.tzinfo is None or now.utcoffset() is None or now > self.deadline_at:
            raise ValueError("session deadline exceeded")
        if fencing_token != self.fencing_token:
            raise ValueError("stale fencing token")
        if state not in _TRANSITIONS[self.state]:
            raise ValueError(f"illegal session transition: {self.state}->{state}")
        attempt = self.attempt + (1 if self.state == "RETRYABLE_FAILED" else 0)
        if attempt > self.max_attempts:
            raise ValueError("retry budget exhausted")
        return replace(
            self,
            state=state,
            revision=self.revision + 1,
            attempt=attempt,
            checkpoint_reference_id=checkpoint_reference_id or self.checkpoint_reference_id,
        )


__all__ = ["ExtractionSession", "SessionState"]
