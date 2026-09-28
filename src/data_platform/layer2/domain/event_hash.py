"""RFC 8785 SHA-256 digest for layer1.asset.published payloads."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

import rfc8785

EVENT_HASH_ALGORITHM = "sha256-jcs-f008-event-v1"


def _jsonable(value: object) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def event_payload_sha256(event: Mapping[str, object]) -> str:
    encoded = rfc8785.dumps(_jsonable(dict(event)))
    return hashlib.sha256(encoded).hexdigest()
