"""Payload-safe correlation and audit append protocols."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_type: str
    organization_id: str
    correlation_id: str
    outcome_code: str
    occurred_at: datetime
    identifiers: tuple[tuple[str, str], ...] = ()
    counts: tuple[tuple[str, int], ...] = ()


class AuditAppender(Protocol):
    def append(self, event: AuditEvent) -> None: ...


__all__ = ["AuditAppender", "AuditEvent"]
