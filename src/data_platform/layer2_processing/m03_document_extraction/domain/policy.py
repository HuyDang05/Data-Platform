"""Immutable extraction policy and deterministic route rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .canonicalization import canonical_json
from .identifiers import parser_policy_id

DocumentFormat = Literal["PDF", "DOCX", "TXT"]


@dataclass(frozen=True, slots=True)
class ExtractionPolicy:
    policy_id: str = "document-extraction-mvp"
    version: str = "1.0"
    max_file_bytes: int = 100 * 1024 * 1024
    range_bytes: int = 4 * 1024 * 1024
    max_unit_bytes: int = 8 * 1024 * 1024
    max_unit_elements: int = 500
    parser_timeout_seconds: int = 30
    max_pdf_pages: int = 10_000
    max_pdf_decoded_page_bytes: int = 64 * 1024 * 1024
    max_docx_expanded_bytes: int = 512 * 1024 * 1024
    max_docx_ratio: int = 100
    max_docx_entries: int = 10_000
    max_docx_path_depth: int = 16
    max_paragraphs: int = 1_000_000
    max_cells: int = 1_000_000
    max_elements: int = 1_000_000
    included_docx_parts: tuple[str, ...] = ("word/document.xml",)

    def __post_init__(self) -> None:
        numeric = (
            self.max_file_bytes,
            self.range_bytes,
            self.max_unit_bytes,
            self.max_unit_elements,
            self.parser_timeout_seconds,
        )
        if any(value <= 0 for value in numeric):
            raise ValueError("policy limits must be positive")
        if self.range_bytes > self.max_file_bytes or self.max_unit_bytes > self.max_file_bytes:
            raise ValueError("bounded work units cannot exceed the file limit")

    @property
    def checksum(self) -> str:
        import dataclasses

        return parser_policy_id(dataclasses.asdict(self))


MIME_ROUTES: dict[str, DocumentFormat] = {
    "application/pdf": "PDF",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
    "text/plain": "TXT",
}


def signature_format(prefix: bytes) -> DocumentFormat | None:
    if prefix.startswith(b"%PDF-"):
        return "PDF"
    if prefix.startswith(b"PK\x03\x04"):
        return "DOCX"
    if prefix.startswith(b"\xef\xbb\xbf") or (
        b"\x00" not in prefix and not prefix.startswith(b"PK")
    ):
        try:
            prefix.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError:
            return None
        return "TXT"
    return None


def route(mime_type: str, prefix: bytes) -> DocumentFormat:
    from .errors import UnsupportedFile

    expected = MIME_ROUTES.get(mime_type)
    observed = signature_format(prefix)
    if expected is None or observed != expected:
        raise UnsupportedFile()
    return expected


def policy_material(policy: ExtractionPolicy) -> bytes:
    import dataclasses

    return canonical_json(dataclasses.asdict(policy))


__all__ = [
    "MIME_ROUTES",
    "DocumentFormat",
    "ExtractionPolicy",
    "policy_material",
    "route",
    "signature_format",
]
