"""Canonical roots and immutable replay classification."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass
from enum import StrEnum
from typing import Any

ROOT_PROFILE = "L3-M03-GRAPH-ROOT-1"


class ReplayDecision(StrEnum):
    INSERT = "INSERT"
    UNCHANGED = "UNCHANGED"
    CONFLICT = "CONFLICT"


def canonical_json(value: Any) -> bytes:
    serializable = asdict(value) if is_dataclass(value) and not isinstance(value, type) else value
    return json.dumps(
        serializable,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")


def graph_root(value: Any) -> str:
    envelope = {"profile": ROOT_PROFILE, "value": value}
    return hashlib.sha256(canonical_json(envelope)).hexdigest()


def classify_replay(existing_checksum: str | None, requested_checksum: str) -> ReplayDecision:
    if existing_checksum is None:
        return ReplayDecision.INSERT
    if existing_checksum == requested_checksum:
        return ReplayDecision.UNCHANGED
    return ReplayDecision.CONFLICT


__all__ = ["ROOT_PROFILE", "ReplayDecision", "canonical_json", "classify_replay", "graph_root"]
