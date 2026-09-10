"""Injectable UTC clocks for deterministic workflows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    """Application-owned time source."""

    def now(self) -> datetime:
        """Return the current timezone-aware UTC instant."""
        ...


@dataclass(frozen=True, slots=True)
class SystemClock:
    """Production clock backed by the operating system."""

    def now(self) -> datetime:
        return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class FixedClock:
    """Deterministic clock for tests and replayable decisions."""

    instant: datetime

    def __post_init__(self) -> None:
        if self.instant.tzinfo is None or self.instant.utcoffset() is None:
            raise ValueError("FixedClock instant must be timezone-aware UTC")
        if self.instant.utcoffset() != UTC.utcoffset(self.instant):
            raise ValueError("FixedClock instant must be timezone-aware UTC")
        object.__setattr__(self, "instant", self.instant.astimezone(UTC))

    def now(self) -> datetime:
        return self.instant
