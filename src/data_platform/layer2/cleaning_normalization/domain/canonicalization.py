"""Registered deterministic serialization and identity functions."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel

CANONICALIZATION_VERSION = "L2-M04-CANONICAL-JSON-V1"


def _canonical(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return _canonical(value.model_dump(mode="python", exclude_none=True))
    if isinstance(value, dict):
        return {str(key): _canonical(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, (UUID, Enum)):
        return str(value.value if isinstance(value, Enum) else value)
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("naive datetime is not canonical")
        return value.isoformat(timespec="microseconds")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non-finite decimal is forbidden")
        return format(value, "f")
    if isinstance(value, float):
        raise TypeError("binary float is forbidden")
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(f"unsupported canonical type: {type(value).__name__}")


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        _canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def checksum(domain: str, value: Any) -> str:
    if not domain or any(character.isspace() for character in domain):
        raise ValueError("checksum domain must be a non-empty token")
    payload = domain.encode("ascii") + b"\x00" + canonical_bytes(value)
    return hashlib.sha256(payload).hexdigest()


__all__ = ["CANONICALIZATION_VERSION", "canonical_bytes", "checksum"]
