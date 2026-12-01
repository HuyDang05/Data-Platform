"""Immutable primitive values used by the M07 domain."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import Any


class FieldState(StrEnum):
    VALID = "VALID"
    MISSING = "MISSING"
    EXPLICIT_NULL = "EXPLICIT_NULL"
    EMPTY = "EMPTY"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    REDACTED = "REDACTED"


@dataclass(frozen=True, slots=True)
class TypedField:
    state: FieldState
    value: Any = None

    def __post_init__(self) -> None:
        if (self.state is FieldState.VALID) != (self.value is not None):
            raise ValueError("only VALID fields carry a business value")


@dataclass(frozen=True, slots=True)
class VersionRef:
    id: str
    version: int
    checksum: str

    def __post_init__(self) -> None:
        if not self.id or self.version < 1 or not self.checksum.startswith("sha256:"):
            raise ValueError("invalid versioned reference")


@dataclass(frozen=True, slots=True)
class RetrievalScoreSet:
    lexical_rank: int | None = None
    lexical_score: float | None = None
    dense_rank: int | None = None
    dense_score: float | None = None
    fused_rank: int | None = None
    fused_score: float | None = None
    fusion_owner: str | None = None

    def __post_init__(self) -> None:
        pairs = (
            (self.lexical_rank, self.lexical_score),
            (self.dense_rank, self.dense_score),
            (self.fused_rank, self.fused_score),
        )
        if any((rank is None) != (score is None) for rank, score in pairs):
            raise ValueError("score namespaces require complete rank/score pairs")
        if any(score is not None and not isfinite(score) for _, score in pairs):
            raise ValueError("scores must be finite")
        if self.fused_rank is not None and self.fusion_owner != "L4_M04_RRF_V1":
            raise ValueError("only M04 may own a fused score")


__all__ = ["FieldState", "RetrievalScoreSet", "TypedField", "VersionRef"]
