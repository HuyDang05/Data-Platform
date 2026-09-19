"""PDF text parser: page locations, encrypted PARSE_BLOCKED, no invented pages."""

from __future__ import annotations

from pathlib import Path

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode
from data_platform.layer1.infrastructure.parsers.pdf import PDF_PARSER_PROFILE, PdfTextParser

FIXTURES = Path("infra/fixtures/docs")


def _content(path: Path, media_type: str = "application/pdf") -> DocumentContent:
    payload = path.read_bytes()
    return DocumentContent(
        canonical_reference=path.as_posix(),
        checksum_sha256="a" * 64,
        media_type=media_type,
        payload=payload,
    )


def test_pdf_page_text_uses_one_based_pages_and_extractable_terms() -> None:
    blocks = PdfTextParser().parse(_content(FIXTURES / "return-policy-sop.pdf"))
    assert PdfTextParser.profile_id == PDF_PARSER_PROFILE
    assert [block.location["page_start"] for block in blocks] == [1, 2, 3]
    assert all(block.location["location_kind"] == "PDF_PAGE" for block in blocks)
    assert any("Dieu kien doi tra" in block.text for block in blocks)
    assert all(int(block.location["page_start"]) >= 1 for block in blocks)


def test_encrypted_pdf_is_parse_blocked_without_password_attempt() -> None:
    parser = PdfTextParser()
    with pytest.raises(DocumentationContextError) as raised:
        parser.parse(_content(FIXTURES / "encrypted.pdf"))
    assert raised.value.code == Layer1V4ErrorCode.PARSE_BLOCKED.value


def test_pdf_does_not_invent_a_page_when_the_file_has_no_pages() -> None:
    from io import BytesIO

    from pypdf import PdfWriter

    buffer = BytesIO()
    PdfWriter().write(buffer)
    empty = DocumentContent(
        canonical_reference="empty.pdf",
        checksum_sha256="b" * 64,
        media_type="application/pdf",
        payload=buffer.getvalue(),
    )
    with pytest.raises(DocumentationContextError) as raised:
        PdfTextParser().parse(empty)
    assert raised.value.code == Layer1V4ErrorCode.NO_EXTRACTABLE_TEXT.value


def test_corrupt_pdf_bytes_are_parse_failed() -> None:
    with pytest.raises(DocumentationContextError) as raised:
        PdfTextParser().parse(
            DocumentContent("broken.pdf", "a" * 64, "application/pdf", b"%PDF-not-valid")
        )
    assert raised.value.code == Layer1V4ErrorCode.PARSE_FAILED.value
