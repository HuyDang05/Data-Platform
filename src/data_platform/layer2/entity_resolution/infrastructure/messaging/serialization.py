import json
from typing import Any

_FORBIDDEN = {"body", "text", "raw_value", "name", "address", "email", "phone"}


def serialize_reference_message(value: Any) -> bytes:
    payload = (
        value.model_dump(mode="json", exclude_none=True) if hasattr(value, "model_dump") else value
    )
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    if any(f'"{field}"' in encoded for field in _FORBIDDEN):
        raise ValueError("message contains content field")
    return encoded.encode()


def deserialize_reference_message(payload: bytes) -> dict[str, object]:
    value = json.loads(payload)
    if not isinstance(value, dict):
        raise ValueError("message must be an object")
    return value
