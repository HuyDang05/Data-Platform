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

from data_platform.layer2.document_extraction.domain import (
    DocxCitation,
    ParserUnitInput,
    ParserUnitResult,
    canonical_json,
)
from data_platform.layer2.document_extraction.domain.documents import DocumentElement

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
        block = 0
        paragraph_ordinal = 0
        table_ordinal = 0
        for item in _body_items(document):
            block += 1
            if block <= unit.start_position:
                continue
            if isinstance(item, Paragraph):
                paragraph_ordinal += 1
                if not item.text:
                    continue
                style_name = item.style.name if item.style is not None else ""
                kind = "HEADING" if style_name.startswith("Heading") else "PARAGRAPH"
                elements.append(
                    make_element(
                        document_version_id=unit.document_version_id,
                        raw_file_sha256=unit.raw_file_sha256,
                        provider_version=unit.provider_version,
                        kind=kind,
                        reading_order=unit.reading_order_start + len(elements),
                        format_ordinal=block,
                        text=item.text,
                        location=DocxCitation(block=block, paragraph=paragraph_ordinal),
                    )
                )
            else:
                table_ordinal += 1
                table = make_element(
                    document_version_id=unit.document_version_id,
                    raw_file_sha256=unit.raw_file_sha256,
                    provider_version=unit.provider_version,
                    kind="TABLE",
                    reading_order=unit.reading_order_start + len(elements),
                    format_ordinal=block,
                    text=None,
                    location=DocxCitation(block=block, table=table_ordinal, row=1, column=1),
                )
                elements.append(table)
                for row_index, row in enumerate(item.rows, start=1):
                    for column_index, cell in enumerate(row.cells, start=1):
                        elements.append(
                            make_element(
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
                        )
                        if len(elements) >= unit.max_elements:
                            break
                    if len(elements) >= unit.max_elements:
                        break
            if len(elements) >= unit.max_elements:
                break
        if not elements:
            raise ValueError("L2-M03-EMPTY-FILE")
        encoded = canonical_json(elements)
        if len(encoded) > unit.max_bytes:
            raise ValueError("L2-M03-LIMIT-EXCEEDED")
        return ParserUnitResult(
            unit_id=unit.unit_id,
            elements=tuple(elements),
            next_position=block,
            complete=block == len(tuple(_body_items(document))),
            canonical_bytes=len(encoded),
        )


__all__ = ["DocxDocumentParser"]
