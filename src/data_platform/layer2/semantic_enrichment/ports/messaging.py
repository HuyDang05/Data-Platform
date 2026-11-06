"""Safe status/review/batch outbox ports."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OutboxMessage:
    organization_id: str
    message_id: str
    topic: str
    payload_ref: str
    payload_checksum: str
    idempotency_key: str


class OutboxPort(Protocol):
    def append(self, message: OutboxMessage) -> None: ...


__all__ = ["OutboxMessage", "OutboxPort"]
