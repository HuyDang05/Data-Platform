"""Canonical JSON and structure fingerprint algorithm v1."""

from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from .errors import DuplicateIdentity

VOLATILE_FIELDS = frozenset(
    {
        "aggregate_version",
        "candidate_id",
        "completed_at",
        "generated_at",
        "latency_ms",
        "manifest_id",
        "observed_health",
        "run_id",
        "status",
        "warning_codes",
    }
)


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("canonical datetimes must be timezone-aware")
        return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite numbers are not canonical")
        return Decimal(str(value)).normalize()
    if isinstance(value, Decimal):
        return value.normalize()
    if isinstance(value, dict):
        return {
            unicodedata.normalize("NFC", str(key)): _normalize(item)
            for key, item in value.items()
            if key not in VOLATILE_FIELDS
        }
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    return value


class _CanonicalEncoder(json.JSONEncoder):
    def default(self, value: object) -> object:
        if isinstance(value, Decimal):
            return int(value) if value == value.to_integral() else float(value)
        return super().default(value)


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        _normalize(value),
        cls=_CanonicalEncoder,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def canonical_structure(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    identities = [(str(item.get("kind")), str(item.get("identity"))) for item in items]
    if len(identities) != len(set(identities)):
        raise DuplicateIdentity("duplicate (kind, identity) in canonical structure")
    return sorted(items, key=lambda item: (str(item.get("kind")), str(item.get("identity"))))


def fingerprint(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()
