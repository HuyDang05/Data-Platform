"""Structured, immutable citation locations for extracted elements."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class ByteRangeV1(StrictContract):
    start: int = Field(ge=0)
    end_exclusive: int = Field(ge=1)

    @model_validator(mode="after")
    def ordered(self) -> ByteRangeV1:
        if self.end_exclusive <= self.start:
            raise ValueError("byte range must be ordered")
        return self


class FixedBoxV1(StrictContract):
    scale: Literal[1000] = 1000
    x0: int
    y0: int
    x1: int
    y1: int

    @model_validator(mode="after")
    def ordered(self) -> FixedBoxV1:
        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError("fixed box must be ordered")
        return self


class PdfLocationV1(StrictContract):
    format: Literal["PDF"] = "PDF"
    page: int = Field(ge=1, le=10_000)
    block_ordinal: int = Field(ge=1)
    box: FixedBoxV1 | None = None
    proven_byte_range: ByteRangeV1 | None = None


class DocxLocationV1(StrictContract):
    format: Literal["DOCX"] = "DOCX"
    part_name: Literal["word/document.xml"] = "word/document.xml"
    block_ordinal: int = Field(ge=1, le=1_000_000)
    paragraph_ordinal: int | None = Field(default=None, ge=1)
    heading_level: int | None = Field(default=None, ge=1, le=9)
    table_ordinal: int | None = Field(default=None, ge=1)
    row_ordinal: int | None = Field(default=None, ge=1)
    cell_ordinal: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def exact_branch(self) -> DocxLocationV1:
        paragraph = self.paragraph_ordinal is not None
        cell = all(
            value is not None for value in (self.table_ordinal, self.row_ordinal, self.cell_ordinal)
        )
        if paragraph == cell:
            raise ValueError("DOCX locator requires exactly one paragraph or table-cell branch")
        if cell and self.heading_level is not None:
            raise ValueError("table cell cannot carry heading level")
        return self


class TxtLocationV1(StrictContract):
    format: Literal["TXT"] = "TXT"
    byte_start: int = Field(ge=0)
    byte_end_exclusive: int = Field(ge=1, le=100 * 1024 * 1024)
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    block_ordinal: int = Field(ge=1, le=1_000_000)
    paragraph_ordinal: int = Field(ge=1, le=1_000_000)

    @model_validator(mode="after")
    def ordered(self) -> TxtLocationV1:
        if self.byte_end_exclusive <= self.byte_start or self.line_end < self.line_start:
            raise ValueError("TXT location must be ordered")
        return self


LocationV1 = Annotated[
    PdfLocationV1 | DocxLocationV1 | TxtLocationV1,
    Field(discriminator="format"),
]


class CitationLocatorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    locator_id: Sha256
    document_version_id: Sha256
    element_id: Sha256
    raw_file_sha256: Sha256
    provider_version: str = Field(min_length=1, max_length=512)
    locator_format_version: Literal["L2-M03-CITATION-1"] = "L2-M03-CITATION-1"
    location: LocationV1


__all__ = [
    "ByteRangeV1",
    "CitationLocatorV1",
    "DocxLocationV1",
    "FixedBoxV1",
    "LocationV1",
    "PdfLocationV1",
    "TxtLocationV1",
]
