"""Markdown parser keeps ATX heading hierarchy and section order."""

from __future__ import annotations

from pathlib import Path

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.infrastructure.parsers.markdown import (
    MARKDOWN_PARSER_PROFILE,
    MarkdownParser,
)

FIXTURE = Path("infra/fixtures/docs/customer-360-srs.md")


def test_markdown_keeps_heading_hierarchy_and_section_order() -> None:
    payload = FIXTURE.read_bytes()
    content = DocumentContent(
        canonical_reference=FIXTURE.as_posix(),
        checksum_sha256="d" * 64,
        media_type="text/markdown",
        payload=payload,
    )
    blocks = MarkdownParser().parse(content)
    assert MarkdownParser.profile_id == MARKDOWN_PARSER_PROFILE
    headings = [block.heading_path for block in blocks if block.kind == "heading"]
    assert ("Customer 360",) in headings
    assert ("Customer 360", "Quan hệ nghiệp vụ") in headings
    texts = "\n".join(block.text for block in blocks)
    assert texts.index("Customer 360") < texts.index("customers")
    assert "returns" in texts
    assert all(block.location.get("location_kind") == "HEADING_BLOCK" for block in blocks)
    assert all("page" not in block.location for block in blocks)
