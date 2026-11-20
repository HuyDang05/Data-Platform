from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class OutboxMessage:
    event_id: str
    event_type: str
    organization_id: str
    aggregate_id: str
    safe_payload: dict[str, Any]


class OutboxPublisher:
    def __init__(self, publish: Callable[[OutboxMessage], None]) -> None:
        self._publish = publish

    def publish(self, message: OutboxMessage) -> None:
        forbidden = {"raw", "text", "vector", "secret", "payload"} & {
            key.lower() for key in message.safe_payload
        }
        if forbidden:
            raise ValueError("UNSAFE_OUTBOX_PAYLOAD")
        self._publish(message)


__all__ = ["OutboxMessage", "OutboxPublisher"]
