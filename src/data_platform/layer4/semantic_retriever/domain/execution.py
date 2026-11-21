"""Ephemeral execution state and terminal results."""

from dataclasses import dataclass
from typing import Literal

from .bindings import (
    AuthorizationContext,
    EffectiveFilter,
    FilterProof,
    SnapshotBinding,
    validate_context,
)
from .candidates import SemanticCandidate
from .errors import ReasonCode, RetrievalStatus
from .values import BranchRef, ExecutionBudget, QueryData, SemanticMode


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    request_id: str
    correlation_id: str
    organization_id: str
    plan_id: str
    selected_mode: SemanticMode
    branches: tuple[BranchRef, ...]
    query: QueryData
    authorization: AuthorizationContext
    binding: SnapshotBinding
    effective_filter: EffectiveFilter
    filter_proofs: tuple[FilterProof, ...]
    budget: ExecutionBudget
    planner_warning_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        validate_context(self.organization_id, self.authorization, self.binding)
        expected = {"LEXICAL"} if self.selected_mode is SemanticMode.LEXICAL else {"DENSE"}
        if self.selected_mode is SemanticMode.HYBRID:
            expected = {"LEXICAL", "DENSE"}
        values = [item.modality.value for item in self.branches]
        if set(values) != expected or len(values) != len(expected):
            raise ValueError("branch modalities do not match selected mode")


@dataclass(frozen=True, slots=True)
class BranchOutcome:
    modality: Literal["LEXICAL", "DENSE"]
    status: Literal[
        "OK",
        "DENIED",
        "NOT_READY",
        "FAILED",
        "PROFILE_MISMATCH",
        "VISIBILITY_MISMATCH",
        "QUERY_INVALID",
        "INTEGRITY_MISMATCH",
        "DEADLINE_EXCEEDED",
    ]
    attempt_count: int
    search_call_count: int
    search_path: (
        Literal["EXACT", "HNSW_STRICT_ITERATIVE", "HNSW_BOUNDED_WITH_EXACT_FALLBACK"] | None
    ) = None
    safe_code: str | None = None


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    status: RetrievalStatus
    candidates: tuple[SemanticCandidate, ...] = ()
    branch_outcomes: tuple[BranchOutcome, ...] = ()
    search_call_count: int = 0
    warning_codes: tuple[str, ...] = ()
    error_code: ReasonCode | None = None
    error_message: str | None = None
    fusion_applied: bool = False


__all__ = ["BranchOutcome", "ExecutionContext", "RetrievalResult"]
