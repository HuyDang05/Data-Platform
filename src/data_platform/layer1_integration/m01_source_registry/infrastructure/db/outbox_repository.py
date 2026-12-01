"""Transactional M01 outbox persistence and leasing."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.domain.events import OutboxFact
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    OutboxEventRow,
)


class SqlOutboxStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, fact: OutboxFact) -> None:
        self._session.add(
            OutboxEventRow(
                event_id=fact.event_id,
                organization_id=fact.organization_id,
                source_id=fact.source_id,
                config_version_id=fact.config_version_id,
                event_type=fact.event_type,
                schema_version="1.0",
                payload=dict(fact.payload),
                request_id=fact.request_id,
                correlation_id=fact.correlation_id,
                causation_id=fact.causation_id,
                occurred_at=fact.occurred_at,
                delivery_state="PENDING",
                attempts=0,
                next_attempt_at=fact.occurred_at,
            )
        )

    def lease(self, now: datetime, *, limit: int = 100) -> list[OutboxEventRow]:
        rows = list(
            self._session.execute(
                select(OutboxEventRow)
                .where(
                    OutboxEventRow.delivery_state.in_(("PENDING", "RETRY")),
                    OutboxEventRow.next_attempt_at <= now,
                    (OutboxEventRow.leased_until.is_(None)) | (OutboxEventRow.leased_until < now),
                )
                .order_by(OutboxEventRow.occurred_at, OutboxEventRow.event_id)
                .limit(limit)
                .with_for_update(skip_locked=True)
            ).scalars()
        )
        for row in rows:
            row.delivery_state = "LEASED"
            row.leased_until = now + timedelta(seconds=30)
            row.attempts += 1
        return rows

    def acknowledge(self, event_id: UUID) -> None:
        row = self._session.get(OutboxEventRow, event_id)
        if row is not None:
            row.delivery_state = "PUBLISHED"
            row.leased_until = None

    def release(self, event_id: UUID, retry_at: datetime) -> None:
        row = self._session.get(OutboxEventRow, event_id)
        if row is not None:
            row.delivery_state = "RETRY"
            row.leased_until = None
            row.next_attempt_at = retry_at
