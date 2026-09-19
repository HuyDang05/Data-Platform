"""Pinned P1 document parsers."""

from collections.abc import Sequence

from data_platform.layer1.application.ports.document_parser import DocumentParser
from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode
from data_platform.layer1.infrastructure.parsers.docx import DOCX_PARSER_PROFILE, DocxParser
from data_platform.layer1.infrastructure.parsers.markdown import (
    MARKDOWN_PARSER_PROFILE,
    MarkdownParser,
)
from data_platform.layer1.infrastructure.parsers.pdf import PDF_PARSER_PROFILE, PdfTextParser

__all__ = (
    "DOCX_PARSER_PROFILE",
    "MARKDOWN_PARSER_PROFILE",
    "PDF_PARSER_PROFILE",
    "DocumentParserRegistry",
    "DocxParser",
    "MarkdownParser",
    "PdfTextParser",
)


class DocumentParserRegistry:
    def __init__(self, parsers: Sequence[DocumentParser]) -> None:
        self._parsers = {
            media.split(";", 1)[0].strip().casefold(): parser
            for parser in parsers
            for media in parser.media_types
        }

    def resolve(self, media_type: str) -> DocumentParser:
        parser = self._parsers.get(media_type.split(";", 1)[0].strip().casefold())
        if parser is None:
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_FORMAT_UNSUPPORTED,
                "Document format is not supported",
            )
        return parser
