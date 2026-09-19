"""Semantic index port. P1 ships a disabled adapter only."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode

DISABLED_EMBEDDING_PROFILE = "embedding.disabled.v1"


class EmbeddingIndex(Protocol):
    profile_id: str

    def is_enabled(self) -> bool: ...

    def embed(self, texts: Sequence[str]) -> Sequence[tuple[float, ...]]: ...


class DisabledEmbeddingIndex:
    profile_id = DISABLED_EMBEDDING_PROFILE

    def is_enabled(self) -> bool:
        return False

    def embed(self, texts: Sequence[str]) -> Sequence[tuple[float, ...]]:
        del texts
        raise DocumentationContextError(
            Layer1V4ErrorCode.EMBEDDING_BLOCKED_BY_POLICY,
            "Semantic embedding is disabled for this retrieval policy",
        )
