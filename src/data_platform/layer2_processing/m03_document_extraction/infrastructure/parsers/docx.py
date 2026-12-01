"""Hardened DOCX preflight and deterministic main-body parser."""

from __future__ import annotations

import posixpath
import zipfile
from collections.abc import Callable, Iterator
from io import BytesIO

from docx import Document
from docx.document import Document as DocumentObject
from docx.table import Table
from docx.text.paragraph import Paragraph

from data_platform.layer2_processing.m03_document_extraction.domain import (
    DocxCitation,
    ParserUnitInput,
    ParserUnitResult,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.domain.documents import DocumentElement

from .common import make_element


def _preflight(
    raw: bytes,
    *,
    max_entries: int,
    max_expanded_bytes: int,
    max_ratio: int,
    max_path_depth: int,
) -> None:
    if not raw.startswith(b"PK\x03\x04"):
        raise ValueError("L2-M03-SIGNATURE-MISMATCH")
    try:
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > max_entries:
                raise ValueError("L2-M03-ZIP-BOMB")
            total_compressed = sum(max(item.compress_size, 1) for item in entries)
            total_expanded = sum(item.file_size for item in entries)
            if total_expanded > max_expanded_bytes or total_expanded > total_compressed * max_ratio:
                raise ValueError("L2-M03-ZIP-BOMB")
            for item in entries:
                normalized = posixpath.normpath(item.filename)
                if (
                    normalized.startswith("../")
                    or normalized.startswith("/")
                    or "\\" in item.filename
                    or len(normalized.split("/")) > max_path_depth
                ):
                    raise ValueError("L2-M03-ZIP-BOMB")
            if "word/document.xml" not in archive.namelist():
                raise ValueError("L2-M03-CORRUPT-FILE")
            for name in ("word/document.xml", "word/_rels/document.xml.rels"):
                if name not in archive.namelist():
                    continue
                body = archive.read(name)
                upper = body.upper()
                if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
                    raise ValueError("L2-M03-MALFORMED-XML")
                if name.endswith(".rels") and b'TargetMode="External"' in body:
                    raise ValueError("L2-M03-MALFORMED-XML")
    except ValueError:
        raise
    except (zipfile.BadZipFile, KeyError, OSError) as error:
        raise ValueError("L2-M03-CORRUPT-FILE") from error


def _body_items(document: DocumentObject) -> Iterator[Paragraph | Table]:
    for child in document.element.body.iterchildren():
        if child.tag.endswith("}p"):
            yield Paragraph(child, document)
        elif child.tag.endswith("}tbl"):
            yield Table(child, document)


class DocxDocumentParser:
    name = "python-docx"
    version = "1.2.0"

    def __init__(
        self,
        read_all: Callable[[str], bytes],
        *,
        max_entries: int = 10_000,
        max_expanded_bytes: int = 512 * 1024 * 1024,
        max_ratio: int = 100,
        max_path_depth: int = 16,
    ) -> None:
        self._read_all = read_all
        self._limits = (max_entries, max_expanded_bytes, max_ratio, max_path_depth)

    def parse_unit(self, unit: ParserUnitInput) -> ParserUnitResult:
        raw = self._read_all(unit.raw_file_reference)
        _preflight(
            raw,
            max_entries=self._limits[0],
            max_expanded_bytes=self._limits[1],
            max_ratio=self._limits[2],
            max_path_depth=self._limits[3],
        )
        try:
            document = Document(BytesIO(raw))
        except Exception as error:
            raise ValueError("L2-M03-MALFORMED-XML") from error
        elements: list[DocumentElement] = []
        body_items = tuple(_body_items(document))
        paragraph_ordinal = 0
        table_ordinal = 0
        next_position = unit.start_position
        next_secondary = unit.start_secondary
        for block, item in enumerate(body_items, start=1):
            if isinstance(item, Paragraph):
                paragraph_ordinal += 1
                if block <= unit.start_position:
                    continue
                if not item.text:
                    next_position, next_secondary = block, 0
                    continue
                style_name = item.style.name if item.style is not None else ""
                kind = "HEADING" if style_name.startswith("Heading") else "PARAGRAPH"
                candidate = make_element(
                    document_version_id=unit.document_version_id,
                    raw_file_sha256=unit.raw_file_sha256,
                    provider_version=unit.provider_version,
                    kind=kind,
                    reading_order=unit.reading_order_start + len(elements),
                    format_ordinal=block,
                    text=item.text,
                    location=DocxCitation(block=block, paragraph=paragraph_ordinal),
                )
                if len(canonical_json((*elements, candidate))) > unit.max_bytes:
                    if not elements:
                        raise ValueError("L2-M03-ELEMENT-LIMIT-EXCEEDED")
                    break
                elements.append(candidate)
                next_position, next_secondary = block, 0
            else:
                table_ordinal += 1
                continuing = block == unit.start_position and unit.start_secondary > 0
                if block < unit.start_position or (block == unit.start_position and not continuing):
                    continue
                stable_table_reading_order = 1 + sum(
                    (1 if prior.text else 0)
                    if isinstance(prior, Paragraph)
                    else 1 + sum(len(row.cells) for row in prior.rows)
                    for prior in body_items[: block - 1]
                )
                table = make_element(
                    document_version_id=unit.document_version_id,
                    raw_file_sha256=unit.raw_file_sha256,
                    provider_version=unit.provider_version,
                    kind="TABLE",
                    reading_order=stable_table_reading_order,
                    format_ordinal=block,
                    text=None,
                    location=DocxCitation(block=block, table=table_ordinal, row=1, column=1),
                )
                if not continuing:
                    elements.append(table)
                    if unit.max_elements < 2:
                        raise ValueError("L2-M03-LIMIT-EXCEEDED")
                flattened = tuple(
                    (row_index, column_index, cell)
                    for row_index, row in enumerate(item.rows, start=1)
                    for column_index, cell in enumerate(row.cells, start=1)
                )
                processed_cells = unit.start_secondary if continuing else 0
                for row_index, row in enumerate(item.rows, start=1):
                    for column_index, cell in enumerate(row.cells, start=1):
                        cell_ordinal = (
                            sum(len(prior.cells) for prior in item.rows[: row_index - 1])
                            + column_index
                        )
                        if cell_ordinal <= processed_cells:
                            continue
                        candidate = make_element(
                            document_version_id=unit.document_version_id,
                            raw_file_sha256=unit.raw_file_sha256,
                            provider_version=unit.provider_version,
                            kind="CELL",
                            reading_order=unit.reading_order_start + len(elements),
                            format_ordinal=block,
                            text=cell.text,
                            parent_element_id=table.element_id,
                            location=DocxCitation(
                                block=block,
                                table=table_ordinal,
                                row=row_index,
                                column=column_index,
                            ),
                        )
                        prospective = (*elements, candidate)
                        if len(canonical_json(prospective)) > unit.max_bytes:
                            if len(elements) <= (0 if continuing else 1):
                                raise ValueError("L2-M03-ELEMENT-LIMIT-EXCEEDED")
                            return ParserUnitResult(
                                unit_id=unit.unit_id,
                                elements=tuple(elements),
                                next_position=block,
                                next_secondary=cell_ordinal - 1,
                                complete=False,
                                canonical_bytes=len(canonical_json(elements)),
                            )
                        elements.append(candidate)
                        processed_cells = cell_ordinal
                        if len(elements) >= unit.max_elements:
                            finished = processed_cells == len(flattened)
                            return ParserUnitResult(
                                unit_id=unit.unit_id,
                                elements=tuple(elements),
                                next_position=block,
                                next_secondary=0 if finished else processed_cells,
                                complete=finished and block == len(body_items),
                                canonical_bytes=len(canonical_json(elements)),
                            )
                next_position, next_secondary = block, 0
            if len(elements) >= unit.max_elements:
                break
        if not elements:
            raise ValueError("L2-M03-EMPTY-FILE")
        encoded = canonical_json(elements)
        return ParserUnitResult(
            unit_id=unit.unit_id,
            elements=tuple(elements),
            next_position=next_position,
            next_secondary=next_secondary,
            complete=next_position == len(body_items) and next_secondary == 0,
            canonical_bytes=len(encoded),
        )


__all__ = ["DocxDocumentParser"]
