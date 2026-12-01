"""Chunk, span, citation and link contracts."""

from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import (
    ContentState,
    EmbeddingState,
    ExactRefV1,
    InputMode,
    ProtectedPayloadRefV1,
    Sensitivity,
    Sha256,
    StrictContract,
)


class SpanRole(StrEnum):
    PRIMARY = "PRIMARY"
    OVERLAP = "OVERLAP"
    HEADER_CONTEXT = "HEADER_CONTEXT"
    DEPENDENCY_CONTEXT = "DEPENDENCY_CONTEXT"


class CitationSegmentKind(StrEnum):
    SOURCE = "SOURCE"
    GENERATED_SEPARATOR = "GENERATED_SEPARATOR"
    GENERATED_LABEL = "GENERATED_LABEL"
    MASK_TOKEN = "MASK_TOKEN"  # noqa: S105 - citation segment kind, not a credential


class ChunkLinkKind(StrEnum):
    NEXT = "NEXT"
    PREVIOUS = "PREVIOUS"
    SAME_SECTION = "SAME_SECTION"
    CONDITION_DEPENDENCY = "CONDITION_DEPENDENCY"
    TABLE_CONTINUATION = "TABLE_CONTINUATION"


class ChunkSpanV1(StrictContract):
    contract: Literal["data-platform.l2.m07.chunk-span.v1"] = "data-platform.l2.m07.chunk-span.v1"
    organization_id: str = Field(min_length=1, max_length=64)
    span_id: str = Field(min_length=1, max_length=128)
    source_ref: ExactRefV1
    start_cp: int = Field(ge=0)
    end_cp_exclusive: int = Field(ge=1)
    role: SpanRole
    evidence_ref: ExactRefV1

    @model_validator(mode="after")
    def valid_span(self) -> Self:
        if self.end_cp_exclusive <= self.start_cp:
            raise ValueError("chunk span must be non-empty")
        if any(
            ref.organization_id != self.organization_id
            for ref in (self.source_ref, self.evidence_ref)
        ):
            raise ValueError("chunk span organization mismatch")
        return self


class CitationSegmentV1(StrictContract):
    render_start_cp: int = Field(ge=0)
    render_end_cp_exclusive: int = Field(ge=1)
    kind: CitationSegmentKind
    source_span_ref: ExactRefV1 | None = None
    transform_ref: ExactRefV1 | None = None

    @model_validator(mode="after")
    def valid_segment(self) -> Self:
        if self.render_end_cp_exclusive <= self.render_start_cp:
            raise ValueError("citation segment must be non-empty")
        if self.kind in {CitationSegmentKind.SOURCE, CitationSegmentKind.MASK_TOKEN}:
            if self.source_span_ref is None:
                raise ValueError("source and mask segments require a source span")
        elif self.source_span_ref is not None:
            raise ValueError("generated citation segments cannot claim source evidence")
        return self


class ChunkCitationMapV1(StrictContract):
    contract: Literal["data-platform.l2.m07.chunk-citation-map.v1"] = (
        "data-platform.l2.m07.chunk-citation-map.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    citation_map_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    chunk_artifact_id: Sha256
    rendered_text_checksum: Sha256
    rendered_length_cp: int = Field(ge=0)
    segments: tuple[CitationSegmentV1, ...] = Field(max_length=10000)
    citation_coverage_bp: int = Field(ge=0, le=10000)
    access_policy_ref: ExactRefV1
    checksum: Sha256

    @model_validator(mode="after")
    def ordered_segments(self) -> Self:
        previous = 0
        for segment in self.segments:
            if segment.render_start_cp < previous:
                raise ValueError("citation segments must be ordered and non-overlapping")
            if segment.render_end_cp_exclusive > self.rendered_length_cp:
                raise ValueError("citation segment exceeds rendered text")
            previous = segment.render_end_cp_exclusive
        if self.access_policy_ref.organization_id != self.organization_id:
            raise ValueError("citation access policy organization mismatch")
        return self


class ChunkLinkV1(StrictContract):
    contract: Literal["data-platform.l2.m07.chunk-link.v1"] = "data-platform.l2.m07.chunk-link.v1"
    organization_id: str = Field(min_length=1, max_length=64)
    link_id: str = Field(min_length=1, max_length=128)
    from_chunk_ref: ExactRefV1
    to_chunk_ref: ExactRefV1
    kind: ChunkLinkKind
    justification_ref: ExactRefV1
    access_policy_ref: ExactRefV1


class DocumentChunkV1(StrictContract):
    contract: Literal["data-platform.l2.m07.document-chunk.v1"] = (
        "data-platform.l2.m07.document-chunk.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    artifact_id: Sha256
    version: int = Field(ge=1)
    chunk_set_id: str = Field(min_length=1, max_length=128)
    chunk_key: Sha256
    ordinal: int = Field(ge=0)
    input_mode: InputMode
    source_version_refs: tuple[ExactRefV1, ...] = Field(min_length=1)
    ordered_spans: tuple[ChunkSpanV1, ...] = Field(min_length=1)
    section_path: tuple[str, ...] = Field(default=(), max_length=32)
    chunk_policy_ref: ExactRefV1
    tokenizer_ref: ExactRefV1
    render_profile_ref: ExactRefV1
    text: ProtectedPayloadRefV1
    text_checksum: Sha256
    token_count: int = Field(ge=0)
    context_token_count: int = Field(ge=0, le=700)
    citation_map_ref: ExactRefV1
    access_policy_ref: ExactRefV1
    sensitivity: Sensitivity
    oversized: bool = False
    oversize_reason: Literal["INDIVISIBLE_BLOCK", "OVERSIZE_MODEL_LIMIT"] | None = None
    under_min_reason: str | None = Field(default=None, min_length=1, max_length=64)
    low_value_reason: str | None = Field(default=None, min_length=1, max_length=64)
    semantic_dependency_refs: tuple[ExactRefV1, ...] = ()
    incomplete_context: bool = False
    content_state: ContentState
    embedding_state: EmbeddingState
    content_checksum: Sha256

    @model_validator(mode="after")
    def coherent_chunk(self) -> Self:
        if self.oversized != (self.oversize_reason is not None):
            raise ValueError("oversized and oversize_reason must agree")
        if self.content_state == ContentState.SKIPPED_LOW_VALUE and self.low_value_reason is None:
            raise ValueError("low-value chunks require a reason")
        if self.content_state == ContentState.SKIPPED_LOW_VALUE and (
            self.embedding_state != EmbeddingState.NOT_REQUESTED
        ):
            raise ValueError("low-value chunks cannot request embeddings")
        refs = (
            *self.source_version_refs,
            self.chunk_policy_ref,
            self.tokenizer_ref,
            self.render_profile_ref,
            self.citation_map_ref,
            self.access_policy_ref,
            *self.semantic_dependency_refs,
        )
        if any(ref.organization_id != self.organization_id for ref in refs):
            raise ValueError("chunk references must belong to one organization")
        return self


class ExcludedSourceSegmentV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    source_span_ref: ExactRefV1
    rule_ref: ExactRefV1
    reason_code: str = Field(min_length=1, max_length=64)
    character_count: int = Field(ge=0)
    token_count: int = Field(ge=0)
    audit_ref: ExactRefV1


__all__ = [
    "ChunkCitationMapV1",
    "ChunkLinkKind",
    "ChunkLinkV1",
    "ChunkSpanV1",
    "CitationSegmentKind",
    "CitationSegmentV1",
    "DocumentChunkV1",
    "ExcludedSourceSegmentV1",
    "SpanRole",
]
