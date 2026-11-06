from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OutboxRecord:
    event_id: str
    aggregate_id: str
    event_type: str
    payload_ref: str


class InMemoryMessagingRepository:
    def __init__(self) -> None:
        self.inbox: set[tuple[str, str, str]] = set()
        self.outbox: dict[str, OutboxRecord] = {}
        self.audit: list[dict[str, str]] = []

    def add_outbox(self, record: OutboxRecord) -> None:
        self.outbox.setdefault(record.event_id, record)


__all__ = ["InMemoryMessagingRepository", "OutboxRecord"]
