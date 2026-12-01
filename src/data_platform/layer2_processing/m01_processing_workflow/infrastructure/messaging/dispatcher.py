"""Bounded durable-outbox dispatcher."""

from data_platform.layer2_processing.m01_processing_workflow.ports import (
    CommandPublisher,
    DeliveryStore,
)


class OutboxDispatcher:
    def __init__(self, deliveries: DeliveryStore, publisher: CommandPublisher) -> None:
        self._deliveries, self._publisher = deliveries, publisher

    def dispatch(self, *, limit: int = 100) -> int:
        sent = 0
        for intent in self._deliveries.claim_pending(limit=max(1, min(limit, 200))):
            try:
                self._publisher.publish(intent)
            except Exception:
                self._deliveries.reschedule(intent, reason_code="L2-M01-TRANSPORT-UNAVAILABLE")
                continue
            self._deliveries.mark_published(intent)
            sent += 1
        return sent


__all__ = ["OutboxDispatcher"]
