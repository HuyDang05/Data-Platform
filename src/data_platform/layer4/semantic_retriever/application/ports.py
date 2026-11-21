"""Injected public-boundary ports for semantic retrieval."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from ..domain.bindings import AuthorizationContext, EffectiveFilter, SnapshotBinding
from ..domain.candidates import ModalityCandidate
from ..domain.values import Modality, QueryData, SearchPath, TermWeight, VersionRef, checksum


@dataclass(frozen=True, slots=True)
class PreparationCapability:
    modality: Modality
    state: str
    producer: VersionRef
    profile_root: str
    analyzer_root: str | None = None
    vocabulary_root: str | None = None
    model_id: str | None = None
    model_revision: str | None = None
    preprocessing_fingerprint: str | None = None
    dimension: int | None = None

    def __post_init__(self) -> None:
        checksum(self.profile_root, "profile_root")
        if self.state not in {"AVAILABLE", "DEGRADED", "NOT_READY", "UNSUPPORTED"}:
            raise ValueError("preparation capability state is invalid")
        if self.modality is Modality.LEXICAL:
            if self.analyzer_root is None or self.vocabulary_root is None:
                raise ValueError("lexical capability is incomplete")
            checksum(self.analyzer_root, "analyzer_root")
            checksum(self.vocabulary_root, "vocabulary_root")
        elif any(
            item is None
            for item in (
                self.model_id,
                self.model_revision,
                self.preprocessing_fingerprint,
                self.dimension,
            )
        ):
            raise ValueError("dense capability is incomplete")


@dataclass(frozen=True, slots=True)
class PreparedLexicalQuery:
    producer: VersionRef
    analyzer_root: str
    vocabulary_root: str
    profile_root: str
    query_checksum: str
    weights: tuple[TermWeight, ...]

    def __post_init__(self) -> None:
        for name in ("analyzer_root", "vocabulary_root", "profile_root", "query_checksum"):
            checksum(getattr(self, name), name)
        if not 1 <= len(self.weights) <= 1000:
            raise ValueError("lexical weights must contain 1..1000 terms")
        ids = [item.term_id for item in self.weights]
        if ids != sorted(ids) or len(ids) != len(set(ids)):
            raise ValueError("lexical term IDs must be unique and ascending")


@dataclass(frozen=True, slots=True)
class PreparedDenseQuery:
    producer: VersionRef
    model_id: str
    model_revision: str
    preprocessing_fingerprint: str
    profile_root: str
    query_checksum: str
    values: tuple[float, ...]
    normalization: str = "L2"
    distance_metric: str = "COSINE"
    norm_tolerance: float = 1e-5

    def __post_init__(self) -> None:
        for name in ("preprocessing_fingerprint", "profile_root", "query_checksum"):
            checksum(getattr(self, name), name)
        if len(self.values) != 1024 or any(not math.isfinite(item) for item in self.values):
            raise ValueError("dense query must contain 1024 finite values")
        norm = math.sqrt(sum(item * item for item in self.values))
        if self.normalization != "L2" or self.distance_metric != "COSINE":
            raise ValueError("dense normalization or distance metric is invalid")
        if not math.isclose(norm, 1.0, abs_tol=self.norm_tolerance):
            raise ValueError("dense query must be L2 normalized")


PreparedQuery = PreparedLexicalQuery | PreparedDenseQuery


class QueryPreparationPort(Protocol):
    def prepare(self, query: QueryData, capability: PreparationCapability) -> PreparedQuery: ...


@dataclass(frozen=True, slots=True)
class VectorSearchRequest:
    organization_id: str
    correlation_id: str
    authorization: AuthorizationContext
    binding: SnapshotBinding
    profile_root: str
    query: PreparedQuery
    effective_filter: EffectiveFilter
    limit: int
    requested_path: str


class SearchStatus(StrEnum):
    OK = "OK"
    DENIED = "DENIED"
    NOT_READY = "NOT_READY"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class VectorSearchOutcome:
    status: SearchStatus
    modality: Modality
    profile_root: str
    search_path: SearchPath
    candidates: tuple[ModalityCandidate, ...] = ()
    safe_error_code: str | None = None
    retryable: bool = False


class VectorSearchPort(Protocol):
    def search(self, request: VectorSearchRequest) -> VectorSearchOutcome: ...


class Clock(Protocol):
    def now_ms(self) -> int: ...


class Cancellation(Protocol):
    def cancelled(self) -> bool: ...


class SafeTelemetry(Protocol):
    def record(self, values: Mapping[str, str | int | bool]) -> None: ...


__all__ = [
    "Cancellation",
    "Clock",
    "PreparationCapability",
    "PreparedDenseQuery",
    "PreparedLexicalQuery",
    "PreparedQuery",
    "QueryPreparationPort",
    "SafeTelemetry",
    "SearchStatus",
    "VectorSearchOutcome",
    "VectorSearchPort",
    "VectorSearchRequest",
]
