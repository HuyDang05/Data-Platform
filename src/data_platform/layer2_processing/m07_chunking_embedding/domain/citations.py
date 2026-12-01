"""Citation mapping and Unicode coverage validation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class CitationKind(StrEnum):
    SOURCE = "SOURCE"
    GENERATED_SEPARATOR = "GENERATED_SEPARATOR"
    GENERATED_LABEL = "GENERATED_LABEL"
    MASK_TOKEN = "MASK_TOKEN"  # noqa: S105 - citation segment kind, not a credential


@dataclass(frozen=True, slots=True)
class CitationSegment:
    render_start_cp: int
    render_end_cp_exclusive: int
    kind: CitationKind
    source_span_ref: str | None = None

    def __post_init__(self) -> None:
        if self.render_start_cp < 0 or self.render_end_cp_exclusive <= self.render_start_cp:
            raise ValueError("citation segment must be non-empty")
        sourced = self.kind in {CitationKind.SOURCE, CitationKind.MASK_TOKEN}
        if sourced != (self.source_span_ref is not None):
            raise ValueError("only source and mask segments may claim evidence")


def validate_citation_segments(
    segments: tuple[CitationSegment, ...], rendered_length_cp: int
) -> None:
    previous = 0
    for segment in segments:
        if (
            segment.render_start_cp < previous
            or segment.render_end_cp_exclusive > rendered_length_cp
        ):
            raise ValueError("citation map is unordered, overlapping or out of bounds")
        previous = segment.render_end_cp_exclusive


def union_interval_length(intervals: tuple[tuple[int, int], ...]) -> int:
    if not intervals:
        return 0
    total = 0
    start, end = sorted(intervals)[0]
    for next_start, next_end in sorted(intervals)[1:]:
        if next_end <= next_start:
            raise ValueError("coverage intervals must be non-empty")
        if next_start <= end:
            end = max(end, next_end)
        else:
            total += end - start
            start, end = next_start, next_end
    return total + end - start


def citation_coverage_bp(segments: tuple[CitationSegment, ...], rendered_length_cp: int) -> int:
    if rendered_length_cp == 0:
        return 10000
    sourced = tuple(
        (item.render_start_cp, item.render_end_cp_exclusive)
        for item in segments
        if item.kind in {CitationKind.SOURCE, CitationKind.MASK_TOKEN}
    )
    return min(10000, round(union_interval_length(sourced) * 10000 / rendered_length_cp))


__all__ = [
    "CitationKind",
    "CitationSegment",
    "citation_coverage_bp",
    "union_interval_length",
    "validate_citation_segments",
]
