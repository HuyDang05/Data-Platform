"""Structured, redacted audit events (materialization, conflict, search path, fallback, visibility).

Only identifiers and counts are stored; payload-like keys and long or multi-line values are
rejected so text, vectors, PII, secrets and SQL never reach logs/evidence.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import insert
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.ports import AuditEvent

from .db.models import AUDIT_EVENTS

FORBIDDEN_KEYS = frozenset(
    {
        "text",
        "text_masked",
        "values",
        "embedding",
        "vector",
        "weights",
        "payload",
        "payload_ref",
        "query",
        "sql",
        "password",
        "secret",
        "token",
        "dsn",
        "idempotency_key",
    }
)
_MAX_VALUE = 256


def safe_metadata(event: AuditEvent) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    for key, value in event.identifiers:
        if key.lower() in FORBIDDEN_KEYS:
            raise ValueError("audit metadata contains a forbidden payload key")
        if len(value) > _MAX_VALUE or "\n" in value:
            raise ValueError("audit identifier is too long to be an identifier")
        metadata[key] = value
    for key, count in event.counts:
        if key.lower() in FORBIDDEN_KEYS:
            raise ValueError("audit metadata contains a forbidden payload key")
        metadata[key] = int(count)
    return metadata


class SqlAuditSink:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: AuditEvent) -> None:
        self._session.execute(
            insert(AUDIT_EVENTS).values(
                organization_id=event.organization_id,
                event_type=event.event_type,
                correlation_id=event.correlation_id,
                outcome_code=event.outcome_code,
                safe_metadata=safe_metadata(event),
                occurred_at=event.occurred_at,
            )
        )
        self._session.commit()


class MemoryAuditSink:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def append(self, event: AuditEvent) -> None:
        safe_metadata(event)
        self.events.append(event)


__all__ = ["FORBIDDEN_KEYS", "MemoryAuditSink", "SqlAuditSink", "safe_metadata"]
