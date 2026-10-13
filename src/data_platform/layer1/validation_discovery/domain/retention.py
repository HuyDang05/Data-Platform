"""Retention classes and bounded cleanup eligibility."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID


class RetentionClass(StrEnum):
    LIFETIME = "LIFETIME"
    DETAIL_90_DAYS = "DETAIL_90_DAYS"
    RECEIPT_24_HOURS = "RECEIPT_24_HOURS"


WINDOWS = {
    RetentionClass.LIFETIME: None,
    RetentionClass.DETAIL_90_DAYS: timedelta(days=90),
    RetentionClass.RECEIPT_24_HOURS: timedelta(hours=24),
}


@dataclass(frozen=True, slots=True)
class RetainedRecord:
    record_id: UUID
    retention: RetentionClass
    created_at: datetime
    provenance_required: bool = False

    def eligible(self, now: datetime) -> bool:
        window = WINDOWS[self.retention]
        return (
            window is not None and not self.provenance_required and now >= self.created_at + window
        )


def cleanup_batch(records: list[RetainedRecord], *, now: datetime, limit: int) -> tuple[UUID, ...]:
    if limit <= 0:
        raise ValueError("cleanup limit must be positive")
    eligible = sorted(
        (record for record in records if record.eligible(now)), key=lambda item: item.created_at
    )
    return tuple(record.record_id for record in eligible[:limit])
