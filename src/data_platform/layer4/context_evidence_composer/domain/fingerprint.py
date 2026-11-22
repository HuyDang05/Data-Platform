"""Portable canonical JSON fingerprints."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any


def _default(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    if isinstance(value, Enum):
        return value.value
    raise TypeError(f"unsupported canonical value: {type(value).__name__}")


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value,
        default=_default,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def namespaced_sha256(namespace: str, value: Any) -> str:
    digest = hashlib.sha256(namespace.encode("utf-8") + b"\x00" + canonical_json(value)).hexdigest()
    return f"sha256:{digest}"


__all__ = ["canonical_json", "namespaced_sha256"]
