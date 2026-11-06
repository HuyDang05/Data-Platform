from data_platform.layer2.quality_review.infrastructure.db.messaging_repositories import (
    InMemoryMessagingRepository,
    OutboxRecord,
)


class OutboxDispatcher:
    def __init__(self, repository: InMemoryMessagingRepository) -> None:
        self.repository = repository
        self.delivered: set[str] = set()

    def dispatch(self, record: OutboxRecord) -> str:
        self.delivered.add(record.event_id)
        return record.event_id


__all__ = ["OutboxDispatcher"]
