"""Field-level provenance for normalized customer records. Hashes only; no raw PII."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from hashlib import sha256
from json import dumps


def raw_value_hash(raw: object) -> str | None:
    if raw is None:
        return None
    encoded = dumps(raw, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    return sha256(encoded).hexdigest()


def field_provenance(
    *,
    field: str,
    source_path: str,
    raw: object,
    rule_id: str,
    rule_version: str,
    transformed_at: datetime,
    validation_outcome: str,
) -> dict[str, object]:
    return {
        "field": field,
        "source_path": source_path,
        "raw_value_hash": raw_value_hash(raw),
        "raw_value_ref": None,
        "rule_id": rule_id,
        "rule_version": rule_version,
        "transformed_at": transformed_at.isoformat(),
        "validation_outcome": validation_outcome,
    }


def stable_record_checksum(payload: Mapping[str, object]) -> str:
    material = dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    return sha256(material).hexdigest()
