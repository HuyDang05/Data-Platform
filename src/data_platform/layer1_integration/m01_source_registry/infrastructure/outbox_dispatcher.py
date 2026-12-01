"""Lease M01 outbox rows, publish outside their lease transaction, then acknowledge."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1_integration.m01_source_registry.application.ports.runtime import (
    EventPublisher,
)
from data_platform.layer1_integration.m01_source_registry.domain.events import OutboxFact
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.outbox_repository import (
    SqlOutboxStore,
)


class OutboxDispatcher:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        publisher: EventPublisher,
        *,
        batch_size: int = 100,
    ) -> None:
        self._session_factory = session_factory
        self._publisher = publisher
        self._batch_size = batch_size

    def dispatch(self, now: datetime) -> int:
        with self._session_factory.begin() as session:
            rows = SqlOutboxStore(session).lease(now, limit=self._batch_size)
            events = [
                OutboxFact(
                    row.event_id,
                    row.organization_id,
                    row.source_id,
                    row.config_version_id,
                    row.event_type,
                    dict(row.payload),
                    row.request_id,
                    row.correlation_id,
                    row.causation_id,
                    row.occurred_at,
                )
                for row in rows
            ]
        published = 0
        for event in events:
            try:
                self._publisher.publish(event)
            except Exception:
                with self._session_factory.begin() as session:
                    SqlOutboxStore(session).release(event.event_id, now + timedelta(seconds=30))
                continue
            with self._session_factory.begin() as session:
                SqlOutboxStore(session).acknowledge(event.event_id)
            published += 1
        return published
