"""Immutable chunk state and structural link invariants."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .spans import SourceSpan


class ContentState(StrEnum):
    GENERATED = "GENERATED"
    VALIDATED = "VALIDATED"
    SKIPPED_LOW_VALUE = "SKIPPED_LOW_VALUE"
    FAILED = "FAILED"


class EmbeddingState(StrEnum):
    NOT_REQUESTED = "NOT_REQUESTED"
    QUEUED = "QUEUED"
    EMBEDDED = "EMBEDDED"
    NOT_EMBEDDED_POLICY = "NOT_EMBEDDED_POLICY"
    FAILED = "FAILED"


class LinkKind(StrEnum):
    NEXT = "NEXT"
    PREVIOUS = "PREVIOUS"
    SAME_SECTION = "SAME_SECTION"
    CONDITION_DEPENDENCY = "CONDITION_DEPENDENCY"
    TABLE_CONTINUATION = "TABLE_CONTINUATION"


@dataclass(frozen=True, slots=True)
class ChunkLink:
    from_chunk_key: str
    to_chunk_key: str
    kind: LinkKind
    justification_ref: str

    def __post_init__(self) -> None:
        if self.from_chunk_key == self.to_chunk_key:
            raise ValueError("chunk cannot link to itself")


@dataclass(frozen=True, slots=True)
class Chunk:
    artifact_id: str
    chunk_key: str
    partition_key: str
    ordinal: int
    text_checksum: str
    token_count: int
    spans: tuple[SourceSpan, ...]
    access_partition: str
    content_state: ContentState = ContentState.GENERATED
    embedding_state: EmbeddingState = EmbeddingState.NOT_REQUESTED
    oversized: bool = False
    oversize_reason: str | None = None
    under_min_reason: str | None = None
    low_value_reason: str | None = None
    failure_code: str | None = None

    def __post_init__(self) -> None:
        if self.ordinal < 0 or self.token_count <= 0 or not self.spans:
            raise ValueError("chunk requires non-negative order, tokens and evidence")
        if self.oversized != (self.oversize_reason is not None):
            raise ValueError("oversized flag and reason must agree")
        if self.content_state == ContentState.SKIPPED_LOW_VALUE and (
            not self.low_value_reason or self.embedding_state != EmbeddingState.NOT_REQUESTED
        ):
            raise ValueError("low-value chunks require reason and cannot request embedding")
        if self.content_state == ContentState.FAILED and not self.failure_code:
            raise ValueError("failed content requires a stable failure code")

    def validate(self) -> Chunk:
        if self.content_state != ContentState.GENERATED:
            raise ValueError("only generated chunks may be validated")
        return replace(self, content_state=ContentState.VALIDATED)

    def queue_embedding(self) -> Chunk:
        if (
            self.content_state != ContentState.VALIDATED
            or self.embedding_state != EmbeddingState.NOT_REQUESTED
        ):
            raise ValueError("only validated, unrequested chunks may queue embeddings")
        return replace(self, embedding_state=EmbeddingState.QUEUED)


def is_low_value(text: str, *, token_count: int, important: bool = False) -> str | None:
    stripped = text.strip()
    if important:
        return None
    if not stripped:
        return "EMPTY"
    # Separator rules ("-----", "*****") carry no content whatever their length.
    if all(not character.isalnum() for character in stripped):
        return "PUNCTUATION_ONLY"
    return None


__all__ = ["Chunk", "ChunkLink", "ContentState", "EmbeddingState", "LinkKind", "is_low_value"]
