"""Strict refs/checksums-only message serialization."""

from __future__ import annotations

import json
from collections.abc import Mapping

_FORBIDDEN = {"text", "body", "content", "vector", "secret", "token", "password", "api_key", "pii"}


def safe_message(payload: Mapping[str, object]) -> bytes:
    for key, value in payload.items():
        lowered = key.lower()
        if any(term in lowered for term in _FORBIDDEN):
            raise ValueError("unsafe field in M07 message")
        if isinstance(value, (dict, list, tuple, bytes, bytearray)):
            raise ValueError("M07 messages contain scalar refs/checksums/state only")
    return json.dumps(dict(payload), sort_keys=True, separators=(",", ":")).encode("utf-8")


__all__ = ["safe_message"]
