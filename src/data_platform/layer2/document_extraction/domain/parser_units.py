"""Bounded parser-unit frames; extracted text is inert data only."""

from __future__ import annotations

from dataclasses import dataclass

from .documents import DocumentElement


@dataclass(frozen=True, slots=True)
class ParserUnitInput:
    unit_id: str
    format: str
    raw_file_reference: str
    raw_file_sha256: str
    document_version_id: str
    provider_version: str
    reading_order_start: int
    start_position: int
    max_bytes: int
    max_elements: int
    timeout_seconds: int
    start_secondary: int = 0

    def __post_init__(self) -> None:
        if self.format not in {"PDF", "DOCX", "TXT"}:
            raise ValueError("unregistered parser format")
        if (
            self.start_position < 0
            or self.start_secondary < 0
            or min(
                self.max_bytes,
                self.max_elements,
                self.timeout_seconds,
                self.reading_order_start,
            )
            < 1
        ):
            raise ValueError("parser unit bounds must be positive")
        if "://" not in self.raw_file_reference:
            raise ValueError("parser receives an opaque content reference")


@dataclass(frozen=True, slots=True)
class ParserUnitResult:
    unit_id: str
    elements: tuple[DocumentElement, ...]
    next_position: int
    complete: bool
    canonical_bytes: int
    next_secondary: int = 0

    def __post_init__(self) -> None:
        if not self.elements:
            raise ValueError("parser unit cannot commit an empty result")
        if self.next_position < 1 or self.next_secondary < 0 or self.canonical_bytes < 1:
            raise ValueError("parser result must advance")
        orders = [item.reading_order for item in self.elements]
        if orders != sorted(orders) or len(orders) != len(set(orders)):
            raise ValueError("parser result order must be deterministic")


def inert_text(value: str) -> str:
    """Return content unchanged; it is data and never an instruction."""
    if not isinstance(value, str):
        raise TypeError("extracted content must be text")
    return value


__all__ = ["ParserUnitInput", "ParserUnitResult", "inert_text"]
