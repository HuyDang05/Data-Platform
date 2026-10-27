"""Safe body-free extraction observations and evidence values."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ExtractionObservation:
    organization_id: str
    run_id: UUID
    step_run_id: UUID
    session_id: UUID
    correlation_id: UUID
    causation_id: UUID
    event: str
    reason_code: str | None
    file_size_bytes: int | None
    element_count: int | None
    occurred_at: datetime

    def __post_init__(self) -> None:
        if not self.organization_id or not self.event:
            raise ValueError("observation correlation is required")
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("observation time must be timezone-aware")
        if self.file_size_bytes is not None and self.file_size_bytes < 0:
            raise ValueError("file size cannot be negative")
        if self.element_count is not None and self.element_count < 0:
            raise ValueError("element count cannot be negative")


SAFE_OBSERVATION_FIELDS = frozenset(ExtractionObservation.__dataclass_fields__)
PROHIBITED_OBSERVATION_FIELDS = frozenset(
    {"document_body", "content", "text", "credential", "token", "raw_path"}
)

__all__ = [
    "PROHIBITED_OBSERVATION_FIELDS",
    "SAFE_OBSERVATION_FIELDS",
    "ExtractionObservation",
]
