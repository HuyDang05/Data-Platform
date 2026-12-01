"""Bounded pypdf adapter with deterministic page/block extraction."""

from __future__ import annotations

from collections.abc import Callable
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from data_platform.layer2_processing.m03_document_extraction.domain import (
    ParserUnitInput,
    ParserUnitResult,
    PdfCitation,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.domain.documents import DocumentElement

from .common import make_element


class PdfDocumentParser:
    name = "pypdf"
    version = "6.21.2"

    def __init__(
        self,
        read_all: Callable[[str], bytes],
        *,
        max_pages: int = 10_000,
        max_decoded_page_bytes: int = 64 * 1024 * 1024,
    ) -> None:
        self._read_all = read_all
        self._max_pages = max_pages
        self._max_decoded_page_bytes = max_decoded_page_bytes

    def parse_unit(self, unit: ParserUnitInput) -> ParserUnitResult:
        raw = self._read_all(unit.raw_file_reference)
        if not raw.startswith(b"%PDF-"):
            raise ValueError("L2-M03-SIGNATURE-MISMATCH")
        try:
            reader = PdfReader(BytesIO(raw), strict=True)
            if reader.is_encrypted:
                raise ValueError("L2-M03-ENCRYPTED-FILE")
            if not 0 < len(reader.pages) <= self._max_pages:
                raise ValueError("L2-M03-LIMIT-EXCEEDED")
        except ValueError:
            raise
        except (PdfReadError, OSError, TypeError) as error:
            raise ValueError("L2-M03-CORRUPT-FILE") from error

        elements: list[DocumentElement] = []
        start_page = unit.start_position - 1 if unit.start_secondary else unit.start_position
        next_page = start_page
        next_block = unit.start_secondary
        for page_index in range(start_page, len(reader.pages)):
            try:
                text = reader.pages[page_index].extract_text() or ""
            except Exception as error:  # pypdf normalizes many malformed stream failures
                raise ValueError("L2-M03-CORRUPT-FILE") from error
            if len(text.encode("utf-8")) > self._max_decoded_page_bytes:
                raise ValueError("L2-M03-LIMIT-EXCEEDED")
            blocks = tuple(block for block in text.splitlines(keepends=True) if block.strip())
            skip = unit.start_secondary if page_index == start_page else 0
            for block_index, block in enumerate(blocks, start=1):
                if block_index <= skip:
                    continue
                candidate = make_element(
                    document_version_id=unit.document_version_id,
                    raw_file_sha256=unit.raw_file_sha256,
                    provider_version=unit.provider_version,
                    kind="TEXT_BLOCK",
                    reading_order=unit.reading_order_start + len(elements),
                    format_ordinal=block_index,
                    text=block,
                    location=PdfCitation(page=page_index + 1, block=block_index),
                )
                prospective = (*elements, candidate)
                if len(canonical_json(prospective)) > unit.max_bytes:
                    if not elements:
                        raise ValueError("L2-M03-ELEMENT-LIMIT-EXCEEDED")
                    return ParserUnitResult(
                        unit_id=unit.unit_id,
                        elements=tuple(elements),
                        next_position=page_index + 1,
                        next_secondary=block_index - 1,
                        complete=False,
                        canonical_bytes=len(canonical_json(elements)),
                    )
                elements.append(candidate)
                next_page, next_block = page_index + 1, block_index
                if len(elements) == unit.max_elements:
                    if block_index == len(blocks):
                        next_page, next_block = page_index + 1, 0
                    return ParserUnitResult(
                        unit_id=unit.unit_id,
                        elements=tuple(elements),
                        next_position=next_page,
                        next_secondary=next_block,
                        complete=next_block == 0 and next_page >= len(reader.pages),
                        canonical_bytes=len(canonical_json(elements)),
                    )
            next_page, next_block = page_index + 1, 0
        if not elements:
            # A syntactically valid PDF with pages but no extractable text requires
            # the deferred OCR branch; never report an empty successful extraction.
            raise ValueError("L2-M03-OCR-NOT-AVAILABLE")
        encoded = canonical_json(elements)
        return ParserUnitResult(
            unit_id=unit.unit_id,
            elements=tuple(elements),
            next_position=next_page,
            next_secondary=next_block,
            complete=next_page >= len(reader.pages),
            canonical_bytes=len(encoded),
        )


__all__ = ["PdfDocumentParser"]
