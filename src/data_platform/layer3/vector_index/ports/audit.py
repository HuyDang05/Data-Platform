"""Payload-safe audit/evidence sink and clock boundary."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

Clock = Callable[[], datetime]


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Identifiers and counts only; never text, vectors, PII, secrets or SQL."""

    event_type: str
    organization_id: str
    correlation_id: str
    outcome_code: str
    occurred_at: datetime
    identifiers: tuple[tuple[str, str], ...] = ()
    counts: tuple[tuple[str, int], ...] = ()


class AuditSink(Protocol):
    def append(self, event: AuditEvent) -> None: ...


__all__ = ["AuditEvent", "AuditSink", "Clock"]
