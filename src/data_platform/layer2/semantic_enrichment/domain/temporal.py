"""Event-time intervals and business-calendar semantics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

BUSINESS_TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")


@dataclass(frozen=True, slots=True)
class TimeInterval:
    start: datetime
    end: datetime | None = None

    def __post_init__(self) -> None:
        if self.start.tzinfo is None or self.start.utcoffset() is None:
            raise ValueError("interval start must be timezone-aware")
        if self.end is not None:
            if self.end.tzinfo is None or self.end.utcoffset() is None:
                raise ValueError("interval end must be timezone-aware")
            if self.end < self.start:
                raise ValueError("interval is reversed")

    def contains(self, event_time: datetime) -> bool:
        if event_time.tzinfo is None or event_time.utcoffset() is None:
            raise ValueError("event_time must be timezone-aware")
        return self.start <= event_time and (self.end is None or event_time <= self.end)

    def overlaps(self, other: TimeInterval) -> bool:
        return (self.end is None or other.start <= self.end) and (
            other.end is None or self.start <= other.end
        )


def elapsed_calendar_days(start: datetime, end: datetime) -> int:
    if any(value.tzinfo is None or value.utcoffset() is None for value in (start, end)):
        raise ValueError("elapsed-day inputs must be timezone-aware")
    start_date = start.astimezone(BUSINESS_TIMEZONE).date()
    end_date = end.astimezone(BUSINESS_TIMEZONE).date()
    elapsed = (end_date - start_date).days
    if elapsed < 0:
        raise ValueError("elapsed-day range is reversed")
    return elapsed


__all__ = ["BUSINESS_TIMEZONE", "TimeInterval", "elapsed_calendar_days"]
