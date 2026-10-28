from datetime import UTC, datetime

from data_platform.layer2.cleaning_normalization.infrastructure.messaging import (
    OutboxItem,
    dispatch,
)


class Transport:
    def __init__(self) -> None:
        self.payloads: list[bytes] = []

    def publish(self, payload: bytes) -> None:
        self.payloads.append(payload)


def test_outbox_dispatch_is_idempotent_after_acknowledgement() -> None:
    transport = Transport()
    item = dispatch(OutboxItem(b"reference-only"), transport, now=datetime.now(UTC))
    assert item.acknowledged and item.attempts == 1
    assert dispatch(item, transport, now=datetime.now(UTC)) == item
    assert transport.payloads == [b"reference-only"]
