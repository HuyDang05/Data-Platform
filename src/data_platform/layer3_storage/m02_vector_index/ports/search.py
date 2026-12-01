"""Exact/approximate search executor and capability-selection ports.

Executors receive every eligibility predicate (tenant, membership, profile, business filters);
filtering is never left to application-only post-processing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

DenseMode = Literal["EXACT", "HNSW_STRICT_ITERATIVE", "HNSW_BOUNDED_WITH_EXACT_FALLBACK"]


@dataclass(frozen=True, slots=True)
class SearchScope:
    organization_id: str
    manifest_id: str
    manifest_version: int
    membership_states: tuple[str, ...]
    profile_root: str
    limit: int
    classifications: tuple[str, ...]
    asset_ids: tuple[str, ...] = ()
    document_ids: tuple[str, ...] = ()
    document_types: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    chunk_id: str
    chunk_version: int
    score: float


@dataclass(frozen=True, slots=True)
class RankedResult:
    hits: tuple[ScoredChunk, ...]
    eligible_count: int
    candidates_examined: int | None = None


class DenseSearchExecutor(Protocol):
    def search(self, scope: SearchScope, query: tuple[float, ...]) -> RankedResult: ...


class LexicalSearchExecutor(Protocol):
    def search(self, scope: SearchScope, query: dict[int, float]) -> RankedResult: ...


@dataclass(frozen=True, slots=True)
class CapabilityState:
    """Explicit runtime mode; HNSW is selectable only after CP00 capability + CP04 parity gates."""

    status: Literal["AVAILABLE", "DEGRADED", "NOT_CONFIGURED", "NOT_MIGRATED", "UNAVAILABLE"]
    dense_mode: DenseMode = "EXACT"
    hnsw_parity_gate_passed: bool = False
    sparsevec_enabled: bool = False
    pgvector_version: str | None = None

    @property
    def ready(self) -> bool:
        return self.status in {"AVAILABLE", "DEGRADED"}

    def selected_dense_mode(self, requested: str) -> DenseMode:
        if requested == "EXACT" or not self.hnsw_parity_gate_passed:
            return "EXACT"
        return self.dense_mode


__all__ = [
    "CapabilityState",
    "DenseMode",
    "DenseSearchExecutor",
    "LexicalSearchExecutor",
    "RankedResult",
    "ScoredChunk",
    "SearchScope",
]
