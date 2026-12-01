"""Canonical roots, immutable replay and checksum-conflict policies."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime
from enum import Enum
from hashlib import sha256
from typing import Any

from .errors import IntegrityConflict

ROOT_PROFILE = "L3-M01-CURATED-ROOT-1"


def _canonical_value(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return _canonical_value(asdict(value))
    if isinstance(value, dict):
        return {str(key): _canonical_value(item) for key, item in sorted(value.items())}
    if isinstance(value, (tuple, list)):
        return [_canonical_value(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(f"unsupported canonical value: {type(value).__name__}")


def canonical_root(items: Any, *, profile: str = ROOT_PROFILE) -> str:
    if profile != ROOT_PROFILE:
        raise ValueError("unknown canonical root profile")
    payload = json.dumps(
        {"profile": profile, "items": _canonical_value(items)},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class PageIdentity:
    organization_id: str
    manifest_id: str
    manifest_version: int
    group_kind: str
    artifact_id: str
    artifact_version: int
    page_key: str


@dataclass(frozen=True, slots=True)
class PageReceipt:
    identity: PageIdentity
    page_checksum: str
    item_count: int
    item_root: str
    inserted_count: int
    unchanged_count: int
    reference_validation_receipt_id: str
    reference_validation_receipt_checksum: str
    idempotency_key_hash: str
    committed_at: datetime
    correlation_id: str

    def __post_init__(self) -> None:
        if self.item_count < 0 or self.inserted_count + self.unchanged_count != self.item_count:
            raise ValueError("page receipt counts do not reconcile")


def resolve_replay(prior: PageReceipt | None, candidate: PageReceipt) -> PageReceipt | None:
    if prior is None:
        return None
    if prior.identity != candidate.identity:
        return None
    if prior.page_checksum != candidate.page_checksum or prior.item_root != candidate.item_root:
        raise IntegrityConflict("page identity already exists with another checksum/root")
    return prior


def owner_checksum_binding(existing_checksum: str, supplied_checksum: str) -> None:
    if existing_checksum != supplied_checksum:
        raise IntegrityConflict("artifact identity/version checksum conflict")


__all__ = [
    "ROOT_PROFILE",
    "PageIdentity",
    "PageReceipt",
    "canonical_root",
    "owner_checksum_binding",
    "resolve_replay",
]
