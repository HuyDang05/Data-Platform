import json
from typing import Any


def safe_projection(value: Any) -> bytes:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json", exclude_none=True)
    forbidden = {"name", "address", "email", "phone", "body", "text", "raw_value"}
    if isinstance(value, dict) and forbidden & set(value):
        raise ValueError("content field cannot enter safe projection")
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
