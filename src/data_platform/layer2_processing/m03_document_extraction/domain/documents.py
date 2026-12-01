"""Document, element, parser-unit and complete-root invariants."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .citations import Citation

ElementKind = Literal["TEXT_BLOCK", "PARAGRAPH", "HEADING", "TABLE", "CELL"]


@dataclass(frozen=True, slots=True)
class DocumentElement:
    document_version_id: str
    element_id: str
    kind: ElementKind
    reading_order: int
    format_ordinal: int
    citation: Citation
    element_checksum: str
    text: str | None = None
    parent_element_id: str | None = None

    def __post_init__(self) -> None:
        if min(self.reading_order, self.format_ordinal) < 1:
            raise ValueError("element order is one-based")
        if self.citation.document_version_id != self.document_version_id:
            raise ValueError("citation document binding mismatch")
        if self.citation.element_id != self.element_id:
            raise ValueError("citation element binding mismatch")
        if self.kind in {"TEXT_BLOCK", "PARAGRAPH", "HEADING", "CELL"} and self.text is None:
            raise ValueError("text-bearing elements require exact text")
        if self.kind == "TABLE" and self.text is not None:
            raise ValueError("table containers cannot duplicate cell text")


@dataclass(frozen=True, slots=True)
class ParserUnitReceipt:
    unit_id: str
    sequence: int
    first_reading_order: int
    last_reading_order: int
    element_count: int
    checksum: str

    def __post_init__(self) -> None:
        if self.sequence < 1 or self.element_count < 1:
            raise ValueError("unit sequence and count must be positive")
        if self.last_reading_order < self.first_reading_order:
            raise ValueError("unit reading order must advance")
        if self.last_reading_order - self.first_reading_order + 1 != self.element_count:
            raise ValueError("unit must contain a contiguous element range")


@dataclass(frozen=True, slots=True)
class CompleteDocument:
    document_version_id: str
    raw_file_sha256: str
    parser_policy_digest: str
    elements: tuple[DocumentElement, ...]
    units: tuple[ParserUnitReceipt, ...]
    output_checksum: str
    root_checksum: str
    completeness: Literal["COMPLETE"] = "COMPLETE"

    def __post_init__(self) -> None:
        if not self.elements or not self.units:
            raise ValueError("a complete document requires committed units and elements")
        if any(item.document_version_id != self.document_version_id for item in self.elements):
            raise ValueError("element belongs to another document version")
        orders = [item.reading_order for item in self.elements]
        if orders != list(range(1, len(orders) + 1)):
            raise ValueError("document reading order must be unique, contiguous and one-based")
        ids = {item.element_id for item in self.elements}
        if len(ids) != len(self.elements):
            raise ValueError("duplicate element identity")
        for item in self.elements:
            if item.parent_element_id is not None and item.parent_element_id not in ids:
                raise ValueError("missing parent element")


__all__ = [
    "CompleteDocument",
    "DocumentElement",
    "ElementKind",
    "ParserUnitReceipt",
]
