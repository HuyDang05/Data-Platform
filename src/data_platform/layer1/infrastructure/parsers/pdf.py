"""pypdf text extraction per page. Encrypted files are blocked; pages are never invented."""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.ports.document_parser import ParsedBlock
from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode

PDF_PARSER_PROFILE = "parser.pdf-text-pypdf.v1"


class PdfTextParser:
    profile_id = PDF_PARSER_PROFILE
    media_types = frozenset({"application/pdf"})

    def parse(self, content: DocumentContent) -> Sequence[ParsedBlock]:
        try:
            reader = PdfReader(BytesIO(content.payload), strict=False)
        except (PdfReadError, OSError, ValueError, TypeError) as error:
            raise DocumentationContextError(
                Layer1V4ErrorCode.PARSE_FAILED,
                "PDF document could not be parsed",
            ) from error
        if reader.is_encrypted:
            raise DocumentationContextError(
                Layer1V4ErrorCode.PARSE_BLOCKED,
                "Encrypted PDF cannot be parsed",
            )
        blocks: list[ParsedBlock] = []
        for index, page in enumerate(reader.pages):
            try:
                text = (page.extract_text() or "").strip()
            except Exception as error:
                raise DocumentationContextError(
                    Layer1V4ErrorCode.PARSE_FAILED,
                    "PDF page text could not be extracted",
                ) from error
            if not text:
                continue
            page_number = index + 1
            encoded = text.encode()
            blocks.append(
                ParsedBlock(
                    ordinal=len(blocks),
                    kind="page",
                    heading_path=(),
                    location={"location_kind": "PDF_PAGE", "page_start": page_number},
                    text=text,
                    text_checksum=sha256(encoded).hexdigest(),
                )
            )
        if not blocks:
            raise DocumentationContextError(
                Layer1V4ErrorCode.NO_EXTRACTABLE_TEXT,
                "PDF has no extractable text",
            )
        return tuple(blocks)
