"""Immutable values and finite budgets for semantic retrieval."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

SHA256_LENGTH = 64


def nonempty(value: str, name: str) -> None:
    if not value or value.strip() != value:
        raise ValueError(f"{name} is invalid")


def checksum(value: str, name: str) -> None:
    if len(value) != SHA256_LENGTH or any(ch not in "0123456789abcdef" for ch in value):
        raise ValueError(f"{name} must be a lowercase SHA-256 digest")


class Modality(StrEnum):
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"


class SemanticMode(StrEnum):
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"
    HYBRID = "HYBRID"


class Necessity(StrEnum):
    REQUIRED = "REQUIRED"
    OPTIONAL = "OPTIONAL"


class SelectorMode(StrEnum):
    CURRENT = "CURRENT"
    PINNED_MANIFEST = "PINNED_MANIFEST"


class Classification(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


class SearchPath(StrEnum):
    EXACT = "EXACT"
    HNSW_STRICT_ITERATIVE = "HNSW_STRICT_ITERATIVE"
    HNSW_BOUNDED_WITH_EXACT_FALLBACK = "HNSW_BOUNDED_WITH_EXACT_FALLBACK"


@dataclass(frozen=True, slots=True)
class VersionRef:
    id: str
    version: str
    checksum: str

    def __post_init__(self) -> None:
        nonempty(self.id, "id")
        nonempty(self.version, "version")
        checksum(self.checksum, "checksum")


@dataclass(frozen=True, slots=True)
class BranchRef:
    step_id: str
    modality: Modality
    necessity: Necessity
    on_failure: str
    profile_root: str

    def __post_init__(self) -> None:
        nonempty(self.step_id, "step_id")
        checksum(self.profile_root, "profile_root")
        expected = "FAIL_PLAN" if self.necessity is Necessity.REQUIRED else "EMIT_PARTIAL_WARNING"
        if self.on_failure != expected:
            raise ValueError("necessity and on_failure disagree")


@dataclass(frozen=True, slots=True)
class QueryData:
    text: str
    checksum: str

    def __post_init__(self) -> None:
        nonempty(self.text, "query text")
        if len(self.text) > 8192:
            raise ValueError("query text is too long")
        checksum(self.checksum, "query checksum")


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    candidate_depth: int
    top_k: int
    deadline_ms: int
    max_transient_retries: int
    requested_path: str

    def __post_init__(self) -> None:
        if not 1 <= self.candidate_depth <= 50:
            raise ValueError("candidate_depth must be in 1..50")
        if not 1 <= self.top_k <= 20 or self.top_k > self.candidate_depth:
            raise ValueError("top_k must be in 1..20 and no greater than candidate_depth")
        if self.deadline_ms < 1 or not 0 <= self.max_transient_retries <= 2:
            raise ValueError("deadline or retry budget is invalid")
        if self.requested_path not in {"AUTO", "EXACT"}:
            raise ValueError("requested path is invalid")


@dataclass(frozen=True, slots=True)
class TermWeight:
    term_id: int
    weight: float

    def __post_init__(self) -> None:
        if self.term_id < 0 or not math.isfinite(self.weight) or self.weight <= 0:
            raise ValueError("term weight is invalid")


@dataclass(frozen=True, slots=True)
class EvidencePointer:
    citation_map_id: str
    citation_map_version: int
    citation_checksum: str
    evidence_reference_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        nonempty(self.citation_map_id, "citation_map_id")
        if self.citation_map_version < 1:
            raise ValueError("citation_map_version must be positive")
        checksum(self.citation_checksum, "citation_checksum")
        if not self.evidence_reference_ids or len(self.evidence_reference_ids) != len(
            set(self.evidence_reference_ids)
        ):
            raise ValueError("evidence references must be non-empty and unique")
        for item in self.evidence_reference_ids:
            nonempty(item, "evidence_reference_id")


__all__ = [
    "BranchRef",
    "Classification",
    "EvidencePointer",
    "ExecutionBudget",
    "Modality",
    "Necessity",
    "QueryData",
    "SearchPath",
    "SelectorMode",
    "SemanticMode",
    "TermWeight",
    "VersionRef",
    "checksum",
    "nonempty",
]
