"""Strict references-and-checksums-only message serialization."""

import json
from typing import Any

_FORBIDDEN = {
    "body",
    "text",
    "raw_value",
    "prompt",
    "chain_of_thought",
    "email",
    "phone",
    "address",
}
_REQUIRED = {"organization_id", "payload_ref", "payload_checksum"}


def serialize_reference_message(value: Any) -> bytes:
    payload = (
        value.model_dump(mode="json", exclude_none=True) if hasattr(value, "model_dump") else value
    )
    if not isinstance(payload, dict) or not _REQUIRED.issubset(payload):
        raise ValueError("message must carry organization, reference and checksum")
    if _FORBIDDEN.intersection(payload):
        raise ValueError("message contains protected content field")
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def deserialize_reference_message(payload: bytes) -> dict[str, object]:
    value = json.loads(payload)
    if not isinstance(value, dict) or not _REQUIRED.issubset(value):
        raise ValueError("message is not a reference envelope")
    if _FORBIDDEN.intersection(value):
        raise ValueError("message contains protected content field")
    return value
