"""DOCX parser keeps heading path, table headers, and field rows."""

from __future__ import annotations

from pathlib import Path

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.infrastructure.parsers.docx import DOCX_PARSER_PROFILE, DocxParser

FIXTURE = Path("infra/fixtures/docs/data-dictionary-payroll.docx")


def test_docx_preserves_heading_and_table_header_with_field_rows() -> None:
    payload = FIXTURE.read_bytes()
    content = DocumentContent(
        canonical_reference=FIXTURE.as_posix(),
        checksum_sha256="c" * 64,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        payload=payload,
    )
    blocks = DocxParser().parse(content)
    assert DocxParser.profile_id == DOCX_PARSER_PROFILE
    headings = [block for block in blocks if block.kind == "heading"]
    assert any(block.heading_path == ("Nhân sự và tiền lương",) for block in headings)
    tables = [block for block in blocks if block.kind == "table"]
    assert tables
    table = tables[0]
    assert table.location["location_kind"] == "HEADING_BLOCK"
    assert "page" not in table.location
    assert "field" in table.text
    assert "ma_nv" in table.text
    assert "ERP_DB.public.tbl_24" in "\n".join(block.text for block in blocks)


def test_invalid_docx_bytes_are_parse_failed() -> None:
    from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode

    with pytest.raises(DocumentationContextError) as raised:
        DocxParser().parse(
            DocumentContent(
                "bad.docx",
                "c" * 64,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                b"not-a-docx",
            )
        )
    assert raised.value.code == Layer1V4ErrorCode.PARSE_FAILED.value
