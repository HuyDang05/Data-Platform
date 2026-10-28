"""Retry-bounded body-free status dispatcher."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Protocol


class StatusTransport(Protocol):
    def publish(self, payload: bytes) -> None: ...


@dataclass(frozen=True, slots=True)
class OutboxItem:
    payload: bytes
    attempts: int = 0
    acknowledged: bool = False
    next_attempt_at: datetime | None = None


def dispatch(item: OutboxItem, transport: StatusTransport, *, now: datetime) -> OutboxItem:
    if item.acknowledged:
        return item
    if item.attempts >= 5:
        raise RuntimeError("L2-M04-STATUS-RETRY-EXHAUSTED")
    transport.publish(item.payload)
    return replace(
        item,
        attempts=item.attempts + 1,
        acknowledged=True,
        next_attempt_at=now + timedelta(seconds=min(2**item.attempts, 30)),
    )


__all__ = ["OutboxItem", "StatusTransport", "dispatch"]
