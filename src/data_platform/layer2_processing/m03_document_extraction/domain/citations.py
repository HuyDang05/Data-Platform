"""Framework-free citation locations with structural invariants."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .canonicalization import fixed_coordinate


@dataclass(frozen=True, slots=True)
class PdfCitation:
    format: Literal["PDF"] = "PDF"
    page: int = 1
    block: int = 1
    box: tuple[Decimal, Decimal, Decimal, Decimal] | None = None

    def __post_init__(self) -> None:
        if self.page < 1 or self.block < 1:
            raise ValueError("PDF page and block are one-based")
        if self.box is not None:
            x0, y0, x1, y1 = self.box
            if x1 < x0 or y1 < y0:
                raise ValueError("PDF citation box must be ordered")
            tuple(fixed_coordinate(value) for value in self.box)


@dataclass(frozen=True, slots=True)
class DocxCitation:
    format: Literal["DOCX"] = "DOCX"
    part: Literal["word/document.xml"] = "word/document.xml"
    block: int = 1
    paragraph: int | None = None
    table: int | None = None
    row: int | None = None
    column: int | None = None

    def __post_init__(self) -> None:
        if self.block < 1:
            raise ValueError("DOCX block is one-based")
        is_paragraph = self.paragraph is not None and all(
            item is None for item in (self.table, self.row, self.column)
        )
        is_cell = self.paragraph is None and all(
            item is not None for item in (self.table, self.row, self.column)
        )
        if not (is_paragraph or is_cell):
            raise ValueError("DOCX citation must identify one paragraph or one table cell")
        ordinals = (self.paragraph,) if is_paragraph else (self.table, self.row, self.column)
        if any(item is None or item < 1 for item in ordinals):
            raise ValueError("DOCX locations are one-based")


@dataclass(frozen=True, slots=True)
class TxtCitation:
    format: Literal["TXT"] = "TXT"
    byte_start: int = 0
    byte_end_exclusive: int = 1
    line_start: int = 1
    line_end: int = 1
    block: int = 1
    paragraph: int = 1

    def __post_init__(self) -> None:
        if self.byte_start < 0 or self.byte_end_exclusive <= self.byte_start:
            raise ValueError("TXT byte range must be ordered")
        if min(self.line_start, self.line_end, self.block, self.paragraph) < 1:
            raise ValueError("TXT structural locations are one-based")
        if self.line_end < self.line_start:
            raise ValueError("TXT line range must be ordered")


CitationLocation = PdfCitation | DocxCitation | TxtCitation


@dataclass(frozen=True, slots=True)
class Citation:
    locator_id: str
    document_version_id: str
    element_id: str
    raw_file_sha256: str
    provider_version: str
    location: CitationLocation
    locator_format_version: str = "L2-M03-CITATION-1"

    def __post_init__(self) -> None:
        for value in (
            self.locator_id,
            self.document_version_id,
            self.element_id,
            self.raw_file_sha256,
        ):
            if len(value) != 64:
                raise ValueError("citation identities must be SHA-256 values")
        if not self.provider_version:
            raise ValueError("citation requires provider version")


__all__ = ["Citation", "CitationLocation", "DocxCitation", "PdfCitation", "TxtCitation"]
