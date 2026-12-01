"""Bounded parser registry and isolated execution ports."""

from typing import Protocol

from data_platform.layer2_processing.m03_document_extraction.domain import (
    ParserUnitInput,
    ParserUnitResult,
)


class DocumentParser(Protocol):
    name: str
    version: str

    def parse_unit(self, unit: ParserUnitInput) -> ParserUnitResult: ...


class ParserRegistry(Protocol):
    def resolve(self, format_name: str) -> DocumentParser: ...


class BoundedParserRunner(Protocol):
    def run(self, parser: DocumentParser, unit: ParserUnitInput) -> ParserUnitResult: ...


__all__ = ["BoundedParserRunner", "DocumentParser", "ParserRegistry"]
