"""Closed parser registry for the three MVP formats."""

from data_platform.layer2_processing.m03_document_extraction.ports import DocumentParser


class StaticParserRegistry:
    def __init__(self, pdf: DocumentParser, docx: DocumentParser, text: DocumentParser) -> None:
        self._parsers = {"PDF": pdf, "DOCX": docx, "TXT": text}

    def resolve(self, format_name: str) -> DocumentParser:
        try:
            return self._parsers[format_name]
        except KeyError as error:
            raise ValueError("L2-M03-UNSUPPORTED-FILE") from error


__all__ = ["StaticParserRegistry"]
