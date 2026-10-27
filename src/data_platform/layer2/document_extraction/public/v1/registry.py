"""Stable M03 v1 policy and reason-code registry."""

SUPPORTED_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)
PARSER_VERSIONS = {
    "PDF": "pypdf/6.21.2",
    "DOCX": "python-docx/1.2.0",
    "TXT": "m03-strict-utf8/1.0.0",
}
CONTRACT_VERSIONS = frozenset({"1.0"})
REASON_CODES = frozenset(
    {
        "L2-M03-BINDING-MISMATCH",
        "L2-M03-REFERENCE-INACTIVE",
        "L2-M03-IMMUTABLE-EVIDENCE-MISSING",
        "L2-M03-FILE-CHANGED",
        "L2-M03-UNSUPPORTED-FILE",
        "L2-M03-SIGNATURE-MISMATCH",
        "L2-M03-EMPTY-FILE",
        "L2-M03-ENCRYPTED-FILE",
        "L2-M03-CORRUPT-FILE",
        "L2-M03-ENCODING-ERROR",
        "L2-M03-ZIP-BOMB",
        "L2-M03-MALFORMED-XML",
        "L2-M03-LIMIT-EXCEEDED",
        "L2-M03-PARSER-TIMEOUT",
        "L2-M03-CHECKPOINT-MISMATCH",
        "L2-M03-DEADLINE-EXCEEDED",
    }
)
LIMITS = {
    "max_file_bytes": 100 * 1024 * 1024,
    "range_bytes": 4 * 1024 * 1024,
    "max_pdf_pages": 10_000,
    "max_pdf_decoded_page_bytes": 64 * 1024 * 1024,
    "max_docx_expanded_bytes": 512 * 1024 * 1024,
    "max_docx_ratio": 100,
    "max_docx_entries": 10_000,
    "max_docx_path_depth": 16,
    "max_elements": 1_000_000,
    "max_cells": 1_000_000,
    "max_unit_elements": 500,
    "max_unit_bytes": 8 * 1024 * 1024,
    "parser_unit_timeout_seconds": 30,
}

__all__ = ["CONTRACT_VERSIONS", "LIMITS", "PARSER_VERSIONS", "REASON_CODES", "SUPPORTED_MIME_TYPES"]
