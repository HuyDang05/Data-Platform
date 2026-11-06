import pytest

from data_platform.layer2.semantic_enrichment.infrastructure.messaging.adapters import (
    InMemoryOutbox,
)
from data_platform.layer2.semantic_enrichment.infrastructure.messaging.dispatcher import (
    OutboxDispatcher,
)
from data_platform.layer2.semantic_enrichment.infrastructure.messaging.serialization import (
    serialize_reference_message,
)
from data_platform.layer2.semantic_enrichment.ports.messaging import OutboxMessage


def test_refs_only_serialization_and_idempotent_dispatch() -> None:
    with pytest.raises(ValueError, match="protected"):
        serialize_reference_message(
            {"organization_id": "t", "payload_ref": "r", "payload_checksum": "a" * 64, "text": "no"}
        )
    outbox = InMemoryOutbox()
    message = OutboxMessage("t", "m", "status", "ref", "a" * 64, "effect")
    outbox.append(message)
    outbox.append(message)
    calls: list[bytes] = []
    assert OutboxDispatcher(outbox, lambda payload: not calls.append(payload)).dispatch() == 1
    assert OutboxDispatcher(outbox, lambda payload: True).dispatch() == 0
