"""In-memory transports for status, review-intake and semantic batches."""

from dataclasses import asdict

from data_platform.layer2.semantic_enrichment.ports.messaging import OutboxMessage


class InMemoryOutbox:
    def __init__(self) -> None:
        self.messages: dict[str, OutboxMessage] = {}
        self._delivered: set[str] = set()

    def append(self, message: OutboxMessage) -> None:
        prior = self.messages.get(message.idempotency_key)
        if prior is not None and prior != message:
            raise ValueError("outbox idempotency collision")
        self.messages[message.idempotency_key] = message

    def pending(self, limit: int) -> tuple[tuple[str, bytes], ...]:
        from .serialization import serialize_reference_message

        values = [item for key, item in sorted(self.messages.items()) if key not in self._delivered]
        return tuple(
            (item.idempotency_key, serialize_reference_message(asdict(item)))
            for item in values[:limit]
        )

    def acknowledge(self, message_id: str) -> None:
        self._delivered.add(message_id)


__all__ = ["InMemoryOutbox"]
