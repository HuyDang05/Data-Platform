"""Ordered bounded transactional-outbox dispatcher."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def dispatch_pending(
    rows: Iterable[Any], publisher: Any, *, limit: int = 100, max_attempts: int = 5
) -> tuple[str, ...]:
    pending = sorted(
        (row for row in rows if row.state == "PENDING" and row.attempts < max_attempts),
        key=lambda row: (row.aggregate_id, row.sequence),
    )[:limit]
    delivered: list[str] = []
    for row in pending:
        publisher.publish(row.topic, row.payload)
        delivered.append(row.identity)
    return tuple(delivered)


__all__ = ["dispatch_pending"]
