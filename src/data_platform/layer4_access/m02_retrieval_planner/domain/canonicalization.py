"""Safe canonical serialization and stable plan identifiers."""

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
        return {str(key): _safe(value[key]) for key in sorted(value)}
    if isinstance(value, (set, frozenset)):
        return sorted(_safe(item) for item in value)
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    return value


def canonical_bytes(value: object) -> bytes:
    return json.dumps(
        _safe(value), ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode()


def fingerprint(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def stable_step_id(plan_seed: str, scope_key: str, modality: str, ordinal: int) -> str:
    digest = fingerprint((plan_seed, scope_key, modality, ordinal))[:20]
    return f"step-{ordinal:02d}-{modality.lower()}-{digest}"


def stable_plan_id(plan_fingerprint: str) -> str:
    return f"plan-{plan_fingerprint[:24]}"


__all__ = ["canonical_bytes", "fingerprint", "stable_plan_id", "stable_step_id"]
