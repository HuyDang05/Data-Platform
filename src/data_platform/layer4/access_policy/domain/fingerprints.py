"""Canonical integrity helpers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any


def normalize_checksum(value: str) -> str:
    raw = value.removeprefix("sha256:").lower()
    if len(raw) != 64 or any(char not in "0123456789abcdef" for char in raw):
        raise ValueError("invalid sha256 checksum")
    return f"sha256:{raw}"


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def fingerprint(value: Mapping[str, Any] | list[Any] | tuple[Any, ...]) -> str:
    return f"sha256:{hashlib.sha256(canonical_json(value)).hexdigest()}"
