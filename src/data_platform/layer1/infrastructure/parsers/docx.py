"""python-docx parser for headings, paragraphs, and tables with preserved headers."""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha256
from io import BytesIO

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.ports.document_parser import ParsedBlock
from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode

DOCX_PARSER_PROFILE = "parser.docx-python-docx.v1"


def _heading_level(style_name: str | None) -> int | None:
    if style_name is None:
        return None
    lowered = style_name.strip().casefold()
    if not lowered.startswith("heading"):
        return None
    suffix = lowered.replace("heading", "", 1).strip()
    if not suffix.isdigit():
        return 1
    return int(suffix)


class DocxParser:
    profile_id = DOCX_PARSER_PROFILE
    media_types = frozenset(
        {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }
    )

    def parse(self, content: DocumentContent) -> Sequence[ParsedBlock]:
        try:
            document = Document(BytesIO(content.payload))
        except Exception as error:
            raise DocumentationContextError(
                Layer1V4ErrorCode.PARSE_FAILED,
                "DOCX document could not be parsed",
            ) from error
        heading_path: list[str] = []
        blocks: list[ParsedBlock] = []
        for child in document.element.body.iterchildren():
            if child.tag == qn("w:p"):
                paragraph = Paragraph(child, document)
                text = paragraph.text.strip()
                if not text:
                    continue
                level = _heading_level(paragraph.style.name if paragraph.style else None)
                if level is not None:
                    heading_path = heading_path[: max(level - 1, 0)]
                    heading_path.append(text)
                    kind = "heading"
                    path = tuple(heading_path)
                else:
                    kind = "paragraph"
                    path = tuple(heading_path)
                blocks.append(_block(len(blocks), kind, path, text))
            elif child.tag == qn("w:tbl"):
                table = Table(child, document)
                rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
                if not rows:
                    continue
                rendered = "\n".join("\t".join(row) for row in rows if any(row))
                if not rendered.strip():
                    continue
                path = tuple(heading_path)
                location = {
                    "location_kind": "HEADING_BLOCK",
                    "heading_path": list(path),
                    "block_ordinal": len(blocks),
                    "table_id": f"table-{len(blocks)}",
                    "row_start": 0,
                    "row_end": max(len(rows) - 1, 0),
                }
                blocks.append(
                    ParsedBlock(
                        ordinal=len(blocks),
                        kind="table",
                        heading_path=path,
                        location=location,
                        text=rendered,
                        text_checksum=sha256(rendered.encode()).hexdigest(),
                    )
                )
        if not blocks:
            raise DocumentationContextError(
                Layer1V4ErrorCode.NO_EXTRACTABLE_TEXT,
                "DOCX has no extractable text",
            )
        return tuple(blocks)


def _block(ordinal: int, kind: str, path: tuple[str, ...], text: str) -> ParsedBlock:
    return ParsedBlock(
        ordinal=ordinal,
        kind=kind,
        heading_path=path,
        location={
            "location_kind": "HEADING_BLOCK",
            "heading_path": list(path),
            "block_ordinal": ordinal,
        },
        text=text,
        text_checksum=sha256(text.encode()).hexdigest(),
    )
