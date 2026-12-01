"""Strict UTF-8 text parser with exact byte and line citations."""

from __future__ import annotations

import re
from collections.abc import Callable

from data_platform.layer2_processing.m03_document_extraction.domain import (
    ParserUnitInput,
    ParserUnitResult,
    TxtCitation,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.domain.documents import DocumentElement

from .common import make_element


class StrictTextParser:
    name = "m03-strict-utf8"
    version = "1.0.0"

    def __init__(self, read_all: Callable[[str], bytes]) -> None:
        self._read_all = read_all

    def parse_unit(self, unit: ParserUnitInput) -> ParserUnitResult:
        raw = self._read_all(unit.raw_file_reference)
        if not raw:
            raise ValueError("L2-M03-EMPTY-FILE")
        bom = 3 if raw.startswith(b"\xef\xbb\xbf") else 0
        try:
            text = raw.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError as error:
            raise ValueError("L2-M03-ENCODING-ERROR") from error
        if "\x00" in text:
            raise ValueError("L2-M03-ENCODING-ERROR")
        controls = sum(ord(char) < 32 and char not in "\n\r\t" for char in text)
        if controls > max(1, len(text) // 100):
            raise ValueError("L2-M03-ENCODING-ERROR")
        elements: list[DocumentElement] = []
        pattern = re.compile(r"\S(?:.*?\S)?(?=(?:\r?\n){2,}|\Z)", re.DOTALL)
        for ordinal, match in enumerate(pattern.finditer(text), start=1):
            if ordinal <= unit.start_position:
                continue
            start = bom + len(text[: match.start()].encode("utf-8"))
            end = bom + len(text[: match.end()].encode("utf-8"))
            line_start = text.count("\n", 0, match.start()) + 1
            line_end = line_start + match.group().count("\n")
            elements.append(
                make_element(
                    document_version_id=unit.document_version_id,
                    raw_file_sha256=unit.raw_file_sha256,
                    provider_version=unit.provider_version,
                    kind="PARAGRAPH",
                    reading_order=unit.reading_order_start + len(elements),
                    format_ordinal=ordinal,
                    text=match.group(),
                    location=TxtCitation(
                        byte_start=start,
                        byte_end_exclusive=end,
                        line_start=line_start,
                        line_end=line_end,
                        block=ordinal,
                        paragraph=ordinal,
                    ),
                )
            )
            if len(elements) == unit.max_elements:
                break
        if not elements:
            raise ValueError("L2-M03-EMPTY-FILE")
        encoded = canonical_json(elements)
        if len(encoded) > unit.max_bytes:
            raise ValueError("L2-M03-LIMIT-EXCEEDED")
        consumed = elements[-1].format_ordinal
        remaining = any(index > consumed for index, _ in enumerate(pattern.finditer(text), start=1))
        return ParserUnitResult(
            unit_id=unit.unit_id,
            elements=tuple(elements),
            next_position=consumed,
            complete=not remaining,
            canonical_bytes=len(encoded),
        )


__all__ = ["StrictTextParser"]
