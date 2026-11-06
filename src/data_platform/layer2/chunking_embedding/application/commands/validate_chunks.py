"""Chunk/citation/hash validation before immutable staging."""

from __future__ import annotations

from ...domain.chunks import Chunk
from ...domain.citations import CitationSegment, validate_citation_segments


def validate_chunk(
    chunk: Chunk,
    *,
    citations: tuple[CitationSegment, ...],
    rendered_length_cp: int,
    expected_access_partition: str,
) -> Chunk:
    if chunk.access_partition != expected_access_partition:
        raise ValueError("chunk access partition mismatch")
    validate_citation_segments(citations, rendered_length_cp)
    if not all(span.evidence_checksum for span in chunk.spans):
        raise ValueError("chunk evidence is incomplete")
    return chunk.validate()


__all__ = ["validate_chunk"]
