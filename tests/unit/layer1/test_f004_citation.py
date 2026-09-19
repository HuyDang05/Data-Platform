"""Citation resolve: checksum, no fake pages, distinct provenance."""

from __future__ import annotations

from hashlib import sha256
from uuid import uuid4

import pytest

from data_platform.layer1.domain.citation import (
    CitationInvalidReason,
    CitationLocation,
    LocationKind,
    bound_excerpt,
    checksum_matches,
    content_checksum,
    parse_chunk_location,
    provenance_key,
    resolve_citation,
)


def test_pdf_citation_requires_one_based_page() -> None:
    location = parse_chunk_location(
        {"location_kind": "PDF_PAGE", "page_start": 2, "page_end": 2},
        parser_profile="parser.pdf-text-pypdf.v1",
    )
    assert location.kind is LocationKind.PDF_PAGE
    assert location.page_start == 2
    source = "Dieu kien doi tra"
    excerpt = bound_excerpt(source)
    resolved = resolve_citation(
        document_version_id="v1",
        expected_document_version_id="v1",
        location_payload={"location_kind": "PDF_PAGE", "page_start": 2},
        parser_profile="parser.pdf-text-pypdf.v1",
        source_text=source,
        content_checksum_value=content_checksum(source),
        excerpt=excerpt,
    )
    assert resolved.valid is True
    assert resolved.location is not None
    assert resolved.location.page_start == 2


def test_docx_and_markdown_citations_reject_fake_pages() -> None:
    heading = {
        "location_kind": "HEADING_BLOCK",
        "heading_path": ["Nhan su"],
        "block_ordinal": 1,
        "table_id": "table-1",
        "row_start": 0,
        "row_end": 3,
    }
    location = parse_chunk_location(heading, parser_profile="parser.docx-python-docx.v1")
    assert location.kind is LocationKind.HEADING_BLOCK
    assert location.page_start is None
    markdown = parse_chunk_location(
        {
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["Customer 360", "Quan he"],
            "block_ordinal": 0,
        },
        parser_profile="parser.markdown-txt.v1",
    )
    assert markdown.heading_path == ("Customer 360", "Quan he")
    fake = resolve_citation(
        document_version_id="v1",
        expected_document_version_id="v1",
        location_payload={"location_kind": "PDF_PAGE", "page_start": 9},
        parser_profile="parser.docx-python-docx.v1",
        source_text="heading",
        content_checksum_value=content_checksum("heading"),
        excerpt="heading",
    )
    assert fake.valid is False
    assert fake.reason is CitationInvalidReason.FAKE_PAGE


def test_checksum_mismatch_and_rewritten_excerpt_are_invalid() -> None:
    source = "ma_nv is the employee code"
    wrong = resolve_citation(
        document_version_id="v1",
        expected_document_version_id="v1",
        location_payload={
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["Payroll"],
            "block_ordinal": 0,
        },
        parser_profile="parser.docx-python-docx.v1",
        source_text=source,
        content_checksum_value=sha256(b"other").hexdigest(),
        excerpt=source,
    )
    assert wrong.valid is False
    assert wrong.reason is CitationInvalidReason.CHECKSUM_MISMATCH
    rewritten = resolve_citation(
        document_version_id="v1",
        expected_document_version_id="v1",
        location_payload={
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["Payroll"],
            "block_ordinal": 0,
        },
        parser_profile="parser.docx-python-docx.v1",
        source_text=source,
        content_checksum_value=content_checksum(source),
        excerpt="the employee code is ma_nv",
    )
    assert rewritten.valid is False
    assert rewritten.reason is CitationInvalidReason.EXCERPT_REWRITTEN


def test_duplicate_text_keeps_separate_provenance() -> None:
    payload = {
        "location_kind": "HEADING_BLOCK",
        "heading_path": ["Shared"],
        "block_ordinal": 0,
    }
    left = parse_chunk_location(payload, parser_profile="parser.markdown-txt.v1")
    right = parse_chunk_location(
        {**payload, "block_ordinal": 4},
        parser_profile="parser.docx-python-docx.v1",
    )
    doc_a, doc_b = uuid4(), uuid4()
    version_a, version_b = uuid4(), uuid4()
    assert provenance_key(
        document_asset_id=doc_a,
        document_version_id=version_a,
        location=left,
    ) != provenance_key(
        document_asset_id=doc_b,
        document_version_id=version_b,
        location=right,
    )


def test_citation_location_and_parse_edge_cases() -> None:
    with pytest.raises(ValueError, match="1-based page"):
        CitationLocation(kind=LocationKind.PDF_PAGE, page_start=0)
    with pytest.raises(ValueError, match="page_end"):
        CitationLocation(kind=LocationKind.PDF_PAGE, page_start=3, page_end=1)
    with pytest.raises(ValueError, match="heading path"):
        CitationLocation(kind=LocationKind.PDF_PAGE, page_start=1, heading_path=("Intro",))
    with pytest.raises(ValueError, match="invent a page"):
        CitationLocation(kind=LocationKind.HEADING_BLOCK, page_start=1, block_ordinal=0)
    with pytest.raises(ValueError, match="block ordinal"):
        CitationLocation(kind=LocationKind.HEADING_BLOCK, block_ordinal=-1)
    with pytest.raises(ValueError, match="1-based line"):
        CitationLocation(kind=LocationKind.TEXT_RANGE, line_start=0)
    with pytest.raises(ValueError, match="requires a path"):
        CitationLocation(kind=LocationKind.STRUCTURED_PATH, structured_path="")
    with pytest.raises(ValueError, match="positive"):
        bound_excerpt("text", limit=0)
    assert bound_excerpt("", limit=8) == " "
    assert checksum_matches("abc", "short") is False
    ranged = parse_chunk_location({"location_kind": "TEXT_RANGE", "line_start": 4, "line_end": 6})
    assert ranged.kind is LocationKind.TEXT_RANGE
    assert ranged.line_start == 4
    structured = parse_chunk_location(
        {"location_kind": "STRUCTURED_PATH", "structured_path": "$.fields[0]"}
    )
    assert structured.structured_path == "$.fields[0]"
    mismatch = resolve_citation(
        document_version_id="left",
        expected_document_version_id="right",
        location_payload={"location_kind": "PDF_PAGE", "page_start": 1},
        parser_profile="parser.pdf-text-pypdf.v1",
        source_text="x",
        content_checksum_value=content_checksum("x"),
        excerpt="x",
    )
    assert mismatch.reason is CitationInvalidReason.VERSION_MISMATCH
    invalid = resolve_citation(
        document_version_id="v1",
        expected_document_version_id="v1",
        location_payload={"location_kind": "PDF_PAGE", "page_start": True},
        parser_profile="parser.pdf-text-pypdf.v1",
        source_text="x",
        content_checksum_value=content_checksum("x"),
        excerpt="x",
    )
    assert invalid.reason is CitationInvalidReason.LOCATION_INVALID
