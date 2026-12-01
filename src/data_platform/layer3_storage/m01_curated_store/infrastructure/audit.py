"""Durable sanitized audit adapter."""

from sqlalchemy import insert
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import AUDIT_EVENTS
from data_platform.layer3_storage.m01_curated_store.ports import AuditEvent

_FORBIDDEN_KEYS = frozenset(
    {"body", "document_body", "raw_value", "password", "secret", "token", "idempotency_key"}
)


class SqlAuditAppender:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, event: AuditEvent) -> None:
        metadata = {**dict(event.identifiers), **dict(event.counts)}
        if _FORBIDDEN_KEYS.intersection(key.lower() for key in metadata):
            raise ValueError("audit metadata contains a forbidden payload key")
        self._session.execute(
            insert(AUDIT_EVENTS).values(
                organization_id=event.organization_id,
                event_type=event.event_type,
                correlation_id=event.correlation_id,
                outcome_code=event.outcome_code,
                safe_metadata=metadata,
                occurred_at=event.occurred_at,
            )
        )


class MemoryAuditAppender:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def append(self, event: AuditEvent) -> None:
        metadata = {**dict(event.identifiers), **dict(event.counts)}
        if _FORBIDDEN_KEYS.intersection(key.lower() for key in metadata):
            raise ValueError("audit metadata contains a forbidden payload key")
        self.events.append(event)


__all__ = ["MemoryAuditAppender", "SqlAuditAppender"]
