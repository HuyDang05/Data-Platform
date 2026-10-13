"""Transactional outbox claims, retry release, and sent marking."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import OutboxEventRow


class SqlOutboxRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, row: OutboxEventRow) -> None:
        self._session.add(row)

    def claim(
        self, *, owner: str, now: datetime, leased_until: datetime, limit: int
    ) -> list[OutboxEventRow]:
        rows = list(
            self._session.scalars(
                select(OutboxEventRow)
                .where(
                    OutboxEventRow.state == "PENDING",
                    OutboxEventRow.next_attempt_at <= now,
                )
                .order_by(OutboxEventRow.occurred_at, OutboxEventRow.event_id)
                .with_for_update(skip_locked=True)
                .limit(limit)
            )
        )
        for row in rows:
            row.state = "LEASED"
            row.lease_owner = owner
            row.leased_until = leased_until
        return rows

    @staticmethod
    def mark_sent(row: OutboxEventRow) -> None:
        row.state = "SENT"
        row.lease_owner = None
        row.leased_until = None

    @staticmethod
    def release(row: OutboxEventRow, *, next_attempt_at: datetime) -> None:
        row.state = "PENDING"
        row.attempts += 1
        row.lease_owner = None
        row.leased_until = None
        row.next_attempt_at = next_attempt_at
