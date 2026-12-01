"""Canonical hashing and recursive redaction for M01 commands and audit."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import fields, is_dataclass
from datetime import UTC, date, datetime
from enum import Enum
from typing import Any
from uuid import UUID

_SENSITIVE = ("password", "secret", "token", "authorization", "private_key", "api_key")


def sanitize(value: object, key: str = "") -> Any:
    if any(term in key.lower() for term in _SENSITIVE):
        return "[REDACTED]"
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: sanitize(getattr(value, item.name), item.name) for item in fields(value)}
    if isinstance(value, Mapping):
        return {str(item_key): sanitize(item, str(item_key)) for item_key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [sanitize(item) for item in value]
    if isinstance(value, (UUID, Enum)):
        return str(value)
    if isinstance(value, datetime):
        normalized = value.astimezone(UTC) if value.tzinfo is not None else value
        return normalized.isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    return value


def canonical_json(value: object) -> str:
    return json.dumps(sanitize(value), ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def canonical_hash(value: object) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
