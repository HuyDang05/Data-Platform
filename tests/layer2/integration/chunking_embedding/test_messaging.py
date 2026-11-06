from data_platform.layer2.chunking_embedding.infrastructure.messaging.serialization import (
    safe_message,
)


def test_sealed_event_payload_is_refs_only() -> None:
    payload = safe_message({"state": "SEALED", "artifact_ref": "ref", "checksum": "a" * 64})
    assert b"SEALED" in payload and b"vector" not in payload
