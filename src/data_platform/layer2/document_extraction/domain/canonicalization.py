"""Canonical values used by every L2-M03 identity and checksum."""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from enum import Enum
from typing import Any
from uuid import UUID

CANONICALIZATION_VERSION = "L2-M03-CANONICAL-JSON-V1"
COORDINATE_SCALE = Decimal("0.001")


def canonical_utc(value: datetime) -> str:
    """Return one stable UTC representation with microsecond precision."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("canonical datetime must be timezone-aware")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def fixed_coordinate(value: Decimal | int | str) -> str:
    """Encode parser coordinates as fixed-point strings, never binary floats."""
    coordinate = Decimal(value).quantize(COORDINATE_SCALE, rounding=ROUND_HALF_EVEN)
    if not coordinate.is_finite():
        raise ValueError("coordinate must be finite")
    return format(coordinate, ".3f")


def _normalize(value: object) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _normalize(dataclasses.asdict(value))
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise TypeError("canonical object keys must be strings")
        return {key: _normalize(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if isinstance(value, datetime):
        return canonical_utc(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return _normalize(value.value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("canonical decimal must be finite")
        return format(value, "f")
    if isinstance(value, float):
        raise TypeError("binary floats are forbidden in canonical M03 values")
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(f"unsupported canonical value: {type(value).__name__}")


def canonical_json(value: object) -> bytes:
    """Serialize exact canonical UTF-8 JSON."""
    return json.dumps(
        _normalize(value),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")


__all__ = [
    "CANONICALIZATION_VERSION",
    "canonical_json",
    "canonical_utc",
    "fixed_coordinate",
]
