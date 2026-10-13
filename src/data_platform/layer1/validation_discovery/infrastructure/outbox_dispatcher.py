"""Post-commit bounded outbox dispatcher."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol

from .db.outbox_repository import SqlOutboxRepository


class Publisher(Protocol):
    def publish(self, event: dict[str, object]) -> None: ...


def dispatch_batch(
    repository: SqlOutboxRepository,
    publisher: Publisher,
    *,
    owner: str,
    now: datetime,
    limit: int = 100,
) -> int:
    rows = repository.claim(
        owner=owner, now=now, leased_until=now + timedelta(seconds=30), limit=limit
    )
    sent = 0
    for row in rows:
        try:
            publisher.publish(row.payload)
        except Exception:
            repository.release(
                row, next_attempt_at=now + timedelta(seconds=min(300, 2**row.attempts))
            )
        else:
            repository.mark_sent(row)
            sent += 1
    return sent
