"""Framework-free bounded domain values for L4-M08."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

MAX_SCOPES = 4
MAX_VALUES = 100
MAX_OBLIGATIONS = 64
MAX_PROOFS = 20
MAX_HITS = 500
MAX_ACTIONS = 5000


class Decision(StrEnum):
    DENY = "DENY"
    ALLOW = "ALLOW"
    ALLOW_WITH_MASKING = "ALLOW_WITH_MASKING"


class FinalStatus(StrEnum):
    DENIED = "DENIED"
    INSUFFICIENT = "INSUFFICIENT"
    PARTIAL = "PARTIAL"
    NO_MATCH = "NO_MATCH"
    ANSWERED = "ANSWERED"


@dataclass(frozen=True, slots=True)
class RequestAttempt:
    request_id: str
    attempt_id: str
    attempt_number: int
    started_at: datetime
    deadline_at: datetime

    def __post_init__(self) -> None:
        if not self.request_id or not self.attempt_id or self.attempt_number not in (0, 1):
            raise ValueError("invalid request attempt")
        if self.started_at.tzinfo is None or self.deadline_at.tzinfo is None:
            raise ValueError("attempt times must be timezone-aware")
        if self.deadline_at <= self.started_at:
            raise ValueError("deadline must be after start")

    def expired(self, now: datetime | None = None) -> bool:
        return (now or datetime.now(UTC)) >= self.deadline_at


def normalize_values(values: tuple[str, ...], *, maximum: int = MAX_VALUES) -> tuple[str, ...]:
    normalized = tuple(sorted({value.strip() for value in values if value.strip()}))
    if len(normalized) > maximum:
        raise ValueError("value bound exceeded")
    return normalized
