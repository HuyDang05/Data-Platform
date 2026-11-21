"""Canonical digests that sort authority sets but preserve producer page order."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any, cast


def _safe(value: Any) -> Any:
    if is_dataclass(value):
        return _safe(asdict(cast(Any, value)))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _safe(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (set, frozenset)):
        normalized = [_safe(item) for item in value]
        return sorted(normalized, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (tuple, list)):
        return [_safe(item) for item in value]
    return value


def canonical_bytes(value: object) -> bytes:
    return json.dumps(
        _safe(value), ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")


def canonical_digest(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def page_hit_identity(
    *, item_kind: str, item_id: str, membership_id: str | None, artifact_checksum: str | None
) -> str:
    """Hash safe identity/reference metadata only, never protected field payloads."""
    return canonical_digest((item_kind, item_id, membership_id, artifact_checksum))


__all__ = ["canonical_bytes", "canonical_digest", "page_hit_identity"]
