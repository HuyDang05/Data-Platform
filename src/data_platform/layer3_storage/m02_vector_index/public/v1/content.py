"""DRAFT ``ChunkContentPortV1``: authorized masked text + citation segments of exact chunks.

Search never carries text. A caller that already holds search hits asks for their content in a
separate, separately audited read: the same authorization and visibility as search, exact
``(chunk_id, chunk_version)`` keys bound to the hit's citation checksum, and only the segments of
the citation map that came from the source document (``SOURCE``/``MASK_TOKEN``) with their exact
code-point span in the masked rendered text. Generated labels/separators are never returned as
quotable text. Text is the post-mask rendering produced by L2-M07; nothing is unmasked here.
"""

from __future__ import annotations

from typing import Literal, Protocol, Self

from pydantic import Field, model_validator

from .common import (
    AuthorizationContextV1,
    Classification,
    NonEmptyString,
    OrganizationId,
    SafeErrorV1,
    Sha256,
    StrictContract,
    Text,
)
from .search import VisibilityV1

MAX_CONTENT_CHUNKS = 20
MAX_EXCERPT_CODE_POINTS = 4000

ContentErrorCode = Literal[
    "L3-M02-FORBIDDEN",
    "L3-M02-TENANT-MISMATCH",
    "L3-M02-VISIBILITY-MISMATCH",
    "L3-M02-QUERY-INVALID",
    "L3-M02-NOT-READY",
    "L3-M02-RETRYABLE-STORE",
]


class ChunkContentKeyV1(StrictContract):
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    #: The search hit's citation checksum: content is returned only for that exact citation map.
    citation_checksum: Sha256


class ChunkContentRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m02.chunk-content.v1"] = (
        "data-platform.l3.m02.chunk-content.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    authorization: AuthorizationContextV1
    visibility: VisibilityV1
    chunks: tuple[ChunkContentKeyV1, ...] = Field(min_length=1, max_length=MAX_CONTENT_CHUNKS)
    max_code_points_per_chunk: int = Field(default=1200, ge=1, le=MAX_EXCERPT_CODE_POINTS)

    @model_validator(mode="after")
    def unique_chunks(self) -> Self:
        keys = [(item.chunk_id, item.chunk_version) for item in self.chunks]
        if len(keys) != len(set(keys)):
            raise ValueError("chunk keys must be unique")
        return self


class SourceSegmentV1(StrictContract):
    """One quotable span: ``text == rendered_text[start_cp:end_cp_exclusive]``."""

    start_cp: int = Field(ge=0)
    end_cp_exclusive: int = Field(ge=1)
    kind: Literal["SOURCE", "MASK_TOKEN"]
    source_span_ref: Text
    text: str = Field(min_length=1, max_length=MAX_EXCERPT_CODE_POINTS)

    @model_validator(mode="after")
    def exact_span(self) -> Self:
        if self.end_cp_exclusive - self.start_cp != len(self.text):
            raise ValueError("segment text length differs from its code-point span")
        return self


class ChunkContentV1(StrictContract):
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    classification: Classification
    asset_id: Text | None = None
    document_id: Text | None = None
    document_type: Text | None = None
    #: SHA-256 of the full masked rendered text (verified on read).
    text_checksum: Sha256
    rendered_length_cp: int = Field(ge=0)
    citation_map_id: Text
    citation_map_version: int = Field(ge=1)
    citation_checksum: Sha256
    segments: tuple[SourceSegmentV1, ...] = Field(default=(), max_length=10_000)
    #: True when the source segments were cut at ``max_code_points_per_chunk``.
    truncated: bool = False

    @model_validator(mode="after")
    def ordered_segments(self) -> Self:
        previous = 0
        for segment in self.segments:
            if segment.start_cp < previous or segment.end_cp_exclusive > self.rendered_length_cp:
                raise ValueError("segments must be ordered, non-overlapping and in bounds")
            previous = segment.end_cp_exclusive
        return self


class ChunkContentErrorV1(SafeErrorV1):
    code: ContentErrorCode


class ChunkContentResultV1(StrictContract):
    contract: Literal["data-platform.l3.m02.chunk-content-result.v1"] = (
        "data-platform.l3.m02.chunk-content-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    status: Literal["OK", "DENIED", "NOT_READY", "FAILED"]
    items: tuple[ChunkContentV1, ...] = Field(default=(), max_length=MAX_CONTENT_CHUNKS)
    #: Requested keys that are not visible members (or whose citation checksum differs).
    unavailable: tuple[ChunkContentKeyV1, ...] = Field(default=(), max_length=MAX_CONTENT_CHUNKS)
    error: ChunkContentErrorV1 | None = None

    @model_validator(mode="after")
    def honest_status(self) -> Self:
        if (self.status == "OK") == (self.error is not None):
            raise ValueError("only non-OK results carry an error")
        if self.status != "OK" and (self.items or self.unavailable):
            raise ValueError("failed results carry no content")
        return self


class ChunkContentPortV1(Protocol):
    def read_content(self, request: ChunkContentRequestV1) -> ChunkContentResultV1: ...


__all__ = [
    "MAX_CONTENT_CHUNKS",
    "MAX_EXCERPT_CODE_POINTS",
    "ChunkContentErrorV1",
    "ChunkContentKeyV1",
    "ChunkContentPortV1",
    "ChunkContentRequestV1",
    "ChunkContentResultV1",
    "ChunkContentV1",
    "ContentErrorCode",
    "SourceSegmentV1",
]
