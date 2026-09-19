"""Verifiable citation locations, checksums, and faithful excerpts."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256

EXCERPT_LIMIT = 2000
_SHA256 = 64


class LocationKind(StrEnum):
    PDF_PAGE = "PDF_PAGE"
    HEADING_BLOCK = "HEADING_BLOCK"
    TEXT_RANGE = "TEXT_RANGE"
    STRUCTURED_PATH = "STRUCTURED_PATH"


class CitationInvalidReason(StrEnum):
    VERSION_MISMATCH = "VERSION_MISMATCH"
    CHECKSUM_MISMATCH = "CHECKSUM_MISMATCH"
    EXCERPT_REWRITTEN = "EXCERPT_REWRITTEN"
    FAKE_PAGE = "FAKE_PAGE"
    LOCATION_INVALID = "LOCATION_INVALID"


@dataclass(frozen=True, slots=True)
class CitationLocation:
    kind: LocationKind
    page_start: int | None = None
    page_end: int | None = None
    heading_path: tuple[str, ...] = ()
    block_ordinal: int | None = None
    table_id: str | None = None
    row_start: int | None = None
    row_end: int | None = None
    line_start: int | None = None
    line_end: int | None = None
    structured_path: str | None = None

    def __post_init__(self) -> None:
        if self.kind is LocationKind.PDF_PAGE:
            if self.page_start is None or self.page_start < 1:
                raise ValueError("PDF citation requires a 1-based page")
            if self.page_end is not None and self.page_end < self.page_start:
                raise ValueError("PDF page_end must not precede page_start")
            if self.heading_path:
                raise ValueError("PDF citation cannot carry a heading path")
            return
        if self.page_start is not None or self.page_end is not None:
            raise ValueError("non-PDF citation must not invent a page number")
        if self.kind is LocationKind.HEADING_BLOCK:
            if self.block_ordinal is None or self.block_ordinal < 0:
                raise ValueError("heading citation requires a block ordinal")
            return
        if self.kind is LocationKind.TEXT_RANGE:
            if self.line_start is None or self.line_start < 1:
                raise ValueError("text-range citation requires a 1-based line")
            return
        if self.kind is LocationKind.STRUCTURED_PATH and not self.structured_path:
            raise ValueError("structured-path citation requires a path")


@dataclass(frozen=True, slots=True)
class ResolvedCitation:
    valid: bool
    location: CitationLocation | None
    reason: CitationInvalidReason | None = None


def content_checksum(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def bound_excerpt(source_text: str, *, limit: int = EXCERPT_LIMIT) -> str:
    if limit < 1:
        raise ValueError("excerpt limit must be positive")
    excerpt = source_text[:limit]
    return excerpt if excerpt else source_text[:1] or " "


def excerpt_is_faithful(source_text: str, excerpt: str, *, limit: int = EXCERPT_LIMIT) -> bool:
    if not excerpt or len(excerpt) > limit:
        return False
    return source_text.startswith(excerpt) or excerpt == bound_excerpt(source_text, limit=limit)


def checksum_matches(source_text: str, checksum: str) -> bool:
    if len(checksum) != _SHA256:
        return False
    return content_checksum(source_text) == checksum


def parse_chunk_location(
    payload: dict[str, object],
    *,
    parser_profile: str = "",
) -> CitationLocation:
    kind_raw = str(payload.get("location_kind") or "")
    profile = parser_profile.casefold()
    if _is_non_pdf_profile(profile) and (
        "page" in {key.casefold() for key in payload} or kind_raw == LocationKind.PDF_PAGE
    ):
        raise ValueError("non-PDF citation must not invent a page number")
    if kind_raw == LocationKind.PDF_PAGE or profile.startswith("parser.pdf"):
        page_end = payload.get("page_end")
        return CitationLocation(
            kind=LocationKind.PDF_PAGE,
            page_start=_citation_int(payload["page_start"]) or 0,
            page_end=_citation_int(page_end, required=False),
        )
    if kind_raw == LocationKind.TEXT_RANGE:
        line_end = payload.get("line_end")
        return CitationLocation(
            kind=LocationKind.TEXT_RANGE,
            line_start=_citation_int(payload["line_start"]) or 0,
            line_end=_citation_int(line_end, required=False),
        )
    if kind_raw == LocationKind.STRUCTURED_PATH:
        return CitationLocation(
            kind=LocationKind.STRUCTURED_PATH,
            structured_path=str(payload["structured_path"]),
        )
    heading = payload.get("heading_path") or ()
    path = tuple(str(item) for item in heading) if isinstance(heading, (list, tuple)) else ()
    row_start = payload.get("row_start")
    row_end = payload.get("row_end")
    table_id = payload.get("table_id")
    return CitationLocation(
        kind=LocationKind.HEADING_BLOCK,
        heading_path=path,
        block_ordinal=_citation_int(payload.get("block_ordinal") or 0) or 0,
        table_id=str(table_id) if table_id is not None else None,
        row_start=_citation_int(row_start, required=False),
        row_end=_citation_int(row_end, required=False),
    )


def resolve_citation(
    *,
    document_version_id: object,
    expected_document_version_id: object,
    location_payload: dict[str, object],
    parser_profile: str,
    source_text: str,
    content_checksum_value: str,
    excerpt: str,
) -> ResolvedCitation:
    if document_version_id != expected_document_version_id:
        return ResolvedCitation(False, None, CitationInvalidReason.VERSION_MISMATCH)
    try:
        location = parse_chunk_location(location_payload, parser_profile=parser_profile)
    except (KeyError, TypeError, ValueError):
        fake_page = _is_non_pdf_profile(parser_profile) and (
            "page" in {key.casefold() for key in location_payload}
            or location_payload.get("location_kind") == LocationKind.PDF_PAGE
        )
        reason = (
            CitationInvalidReason.FAKE_PAGE if fake_page else CitationInvalidReason.LOCATION_INVALID
        )
        return ResolvedCitation(False, None, reason)
    if not checksum_matches(source_text, content_checksum_value):
        return ResolvedCitation(False, location, CitationInvalidReason.CHECKSUM_MISMATCH)
    if not excerpt_is_faithful(source_text, excerpt):
        return ResolvedCitation(False, location, CitationInvalidReason.EXCERPT_REWRITTEN)
    return ResolvedCitation(True, location, None)


def provenance_key(
    *,
    document_asset_id: object,
    document_version_id: object,
    location: CitationLocation,
) -> tuple[object, object, LocationKind, tuple[object, ...]]:
    return (
        document_asset_id,
        document_version_id,
        location.kind,
        (
            location.page_start,
            location.page_end,
            location.heading_path,
            location.block_ordinal,
            location.table_id,
            location.row_start,
            location.row_end,
            location.line_start,
            location.line_end,
            location.structured_path,
        ),
    )


def _citation_int(value: object, *, required: bool = True) -> int | None:
    if value is None:
        if required:
            raise ValueError("citation coordinate is required")
        return None
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise ValueError("citation coordinate must be an integer")
    return int(value)


def _is_non_pdf_profile(profile: str) -> bool:
    lowered = profile.casefold()
    return any(token in lowered for token in ("docx", "markdown", "json", "yaml", "txt"))
