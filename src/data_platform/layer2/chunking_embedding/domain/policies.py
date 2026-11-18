"""Immutable policy/profile invariants used by the M07 domain."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ExecutionKind(StrEnum):
    REAL_MODEL = "REAL_MODEL"
    DEVELOPMENT_LOCAL = "DEVELOPMENT_LOCAL"
    TEST_FAKE = "TEST_FAKE"
    #: Deterministic, model-free term weighting (BM25 over a pinned vocabulary).
    LEXICAL = "LEXICAL"


#: Kinds that may satisfy a strict "real result" gate: a pinned real model, or
#: a deterministic code-only profile whose output is fully reproducible.
PRODUCTION_EXECUTION_KINDS = frozenset({ExecutionKind.REAL_MODEL, ExecutionKind.LEXICAL})


def satisfies_real_gate(execution_kind: str) -> bool:
    return execution_kind in {item.value for item in PRODUCTION_EXECUTION_KINDS}


@dataclass(frozen=True, slots=True)
class ChunkPolicy:
    policy_root: str
    min_tokens: int = 200
    target_tokens: int = 500
    hard_max_tokens: int = 700
    overlap_tokens: int = 64
    max_repack_passes: int = 2
    render_profile_root: str = "render-v1"
    record_order_rule: str | None = None
    masking_policy_root: str = "mask-v1"

    def __post_init__(self) -> None:
        if not (0 < self.min_tokens <= self.target_tokens <= self.hard_max_tokens):
            raise ValueError("token limits must satisfy min <= target <= hard max")
        if not (0 <= self.overlap_tokens <= 64):
            raise ValueError("overlap must be between 0 and 64 tokens")
        if self.max_repack_passes != 2:
            raise ValueError("M07 requires exactly two bounded repack passes")


@dataclass(frozen=True, slots=True)
class EmbeddingProfile:
    profile_root: str
    provider_id: str
    model_id: str
    tokenizer_root: str
    dimension: int
    model_token_limit: int
    fingerprint: str
    execution_kind: ExecutionKind
    model_revision: str | None = None
    model_digest: str | None = None
    external: bool = False
    max_batch_items: int = 32
    max_batch_tokens: int = 32768
    max_batch_bytes: int = 4 * 1024 * 1024

    def __post_init__(self) -> None:
        if self.dimension <= 0 or self.model_token_limit <= 0:
            raise ValueError("profile dimensions and limits must be positive")
        if not (1 <= self.max_batch_items <= 32):
            raise ValueError("M07 batches contain at most 32 items")
        if self.execution_kind == ExecutionKind.REAL_MODEL and not (
            self.model_revision or self.model_digest
        ):
            raise ValueError("real model profile requires immutable revision or digest")

    def require_real(self) -> None:
        if not satisfies_real_gate(self.execution_kind):
            raise ValueError("only REAL_MODEL or LEXICAL can satisfy a production gate")


__all__ = [
    "PRODUCTION_EXECUTION_KINDS",
    "ChunkPolicy",
    "EmbeddingProfile",
    "ExecutionKind",
    "satisfies_real_gate",
]
