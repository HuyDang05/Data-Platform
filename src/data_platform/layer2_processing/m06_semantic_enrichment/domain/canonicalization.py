"""L2-SEMANTIC-CANONICAL-V1 serialization and hashing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

CANONICALIZATION_VERSION = "L2-SEMANTIC-CANONICAL-V1"


def _canonical(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _canonical(value[key]) for key in sorted(value)}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_canonical(item) for item in value]
        return sorted(items, key=lambda item: canonical_json(item))
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("naive datetime is not canonical")
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non-finite decimal is forbidden")
        return format(value, "f")
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return _canonical(asdict(value))  # type: ignore[arg-type]
    if isinstance(value, float):
        raise TypeError("floating-point values are forbidden")
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(_canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(domain: str, value: Any) -> str:
    if not domain:
        raise ValueError("hash domain is required")
    material = f"{CANONICALIZATION_VERSION}\0{domain}\0{canonical_json(value)}".encode()
    return hashlib.sha256(material).hexdigest()


def collection_root(kind: str, checksums: tuple[str, ...]) -> str:
    if any(len(item) != 64 for item in checksums):
        raise ValueError("collection items must be SHA-256 checksums")
    return digest("collection", {"kind": kind, "count": len(checksums), "items": checksums})


__all__ = ["CANONICALIZATION_VERSION", "canonical_json", "collection_root", "digest"]
