import pytest

from data_platform.layer2.entity_resolution.infrastructure.messaging import (
    InMemoryStatusOutbox,
    OutboxDispatcher,
    deserialize_reference_message,
    serialize_reference_message,
)


def test_reference_serialization_and_outbox_acknowledgement() -> None:
    payload = serialize_reference_message({"state": "SUCCEEDED", "batch_id": "opaque"})
    assert deserialize_reference_message(payload)["state"] == "SUCCEEDED"
    with pytest.raises(ValueError):
        serialize_reference_message({"body": "secret"})
    outbox = InMemoryStatusOutbox()
    outbox.append("org-a", payload)
    assert OutboxDispatcher(outbox, lambda _: True).dispatch() == 1
    assert outbox.pending(10) == ()
