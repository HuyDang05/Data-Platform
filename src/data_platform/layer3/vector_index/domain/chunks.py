"""Masked chunk text, code-point citation map and evidence binding (BR04)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from .errors import IntegrityConflict, ReferenceGap
from .identities import ChunkKey, is_sha256

CLASSIFICATIONS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")
_SOURCED = frozenset({"SOURCE", "MASK_TOKEN"})
_SEGMENT_KINDS = frozenset({"SOURCE", "MASK_TOKEN", "GENERATED_SEPARATOR", "GENERATED_LABEL"})


@dataclass(frozen=True, slots=True)
class CitationSegment:
    start_cp: int
    end_cp_exclusive: int
    kind: str
    source_reference_id: str | None


@dataclass(frozen=True, slots=True)
class CitationMap:
    citation_map_id: str
    version: int
    checksum: str
    rendered_text_checksum: str
    rendered_length_cp: int
    segments: tuple[CitationSegment, ...]

    @classmethod
    def from_owner(cls, value: Mapping[str, Any]) -> CitationMap:
        """Parse the owner M07 citation-map JSON without trusting its shape."""
        try:
            segments = tuple(
                CitationSegment(
                    int(item["render_start_cp"]),
                    int(item["render_end_cp_exclusive"]),
                    str(item["kind"]),
                    None
                    if item.get("source_span_ref") is None
                    else str(item["source_span_ref"]["object_id"]),
                )
                for item in value.get("segments", ())
            )
            return cls(
                str(value["citation_map_id"]),
                int(value["version"]),
                str(value["checksum"]),
                str(value["rendered_text_checksum"]),
                int(value["rendered_length_cp"]),
                segments,
            )
        except (KeyError, TypeError, ValueError) as error:
            raise IntegrityConflict("citation map shape is invalid") from error

    def validate_for(self, text: str, text_checksum: str) -> None:
        """Segments ordered, non-overlapping and inside the rendered code points; sources bound."""
        if self.rendered_text_checksum != text_checksum or self.rendered_length_cp != len(text):
            raise IntegrityConflict("citation map is bound to another rendered text")
        previous = 0
        for segment in self.segments:
            if segment.kind not in _SEGMENT_KINDS:
                raise IntegrityConflict("unknown citation segment kind")
            if not previous <= segment.start_cp < segment.end_cp_exclusive <= len(text):
                raise IntegrityConflict("citation segments must be ordered and in range")
            if (segment.kind in _SOURCED) != (segment.source_reference_id is not None):
                raise IntegrityConflict("citation source binding is inconsistent")
            previous = segment.end_cp_exclusive

    @property
    def source_reference_ids(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                segment.source_reference_id
                for segment in self.segments
                if segment.source_reference_id is not None
            )
        )


@dataclass(frozen=True, slots=True)
class ChunkVersion:
    """One immutable post-mask chunk; text must equal the M07 checksum exactly."""

    key: ChunkKey
    chunk_checksum: str
    chunk_set_id: str
    ordinal: int
    text: str
    text_checksum: str
    citation: CitationMap
    classification: str
    evidence_reference_ids: tuple[str, ...]
    source_reference_ids: tuple[str, ...]
    asset_id: str | None = None
    document_id: str | None = None
    document_type: str | None = None

    def __post_init__(self) -> None:
        if not is_sha256(self.chunk_checksum) or not is_sha256(self.text_checksum):
            raise IntegrityConflict("chunk checksums must be sha256")
        if self.ordinal < 0 or not self.chunk_set_id:
            raise IntegrityConflict("chunk ordinal/set binding is invalid")
        if sha256(self.text.encode("utf-8")).hexdigest() != self.text_checksum:
            raise IntegrityConflict("indexed text is not the M07 post-mask payload")
        self.citation.validate_for(self.text, self.text_checksum)
        if self.classification not in CLASSIFICATIONS:
            raise IntegrityConflict("unknown classification")
        if not self.evidence_reference_ids or not self.source_reference_ids:
            raise ReferenceGap()
        if len(set(self.evidence_reference_ids)) != len(self.evidence_reference_ids):
            raise IntegrityConflict("evidence references must be unique")
        if not set(self.citation.source_reference_ids).issubset(self.evidence_reference_ids):
            raise ReferenceGap("citation source is missing from the evidence binding")


__all__ = ["CLASSIFICATIONS", "ChunkVersion", "CitationMap", "CitationSegment"]
