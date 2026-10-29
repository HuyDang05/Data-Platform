"""Stable, body-free L2-M03 domain failures."""

from __future__ import annotations


class ExtractionError(Exception):
    def __init__(self, reason_code: str, retryable: bool = False) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.retryable = retryable

    def __str__(self) -> str:
        return self.reason_code


class BindingMismatch(ExtractionError):
    def __init__(self) -> None:
        super().__init__("L2-M03-BINDING-MISMATCH")


class UnsupportedFile(ExtractionError):
    def __init__(self) -> None:
        super().__init__("L2-M03-UNSUPPORTED-FILE")


class FileChanged(ExtractionError):
    def __init__(self) -> None:
        super().__init__("L2-M03-FILE-CHANGED")


class SafetyLimitExceeded(ExtractionError):
    def __init__(self, reason_code: str = "L2-M03-LIMIT-EXCEEDED") -> None:
        super().__init__(reason_code)


class ParserTimeout(ExtractionError):
    def __init__(self) -> None:
        super().__init__("L2-M03-PARSER-TIMEOUT", retryable=True)


class CheckpointMismatch(ExtractionError):
    def __init__(self) -> None:
        super().__init__("L2-M03-CHECKPOINT-MISMATCH")


STABLE_FAILURES = frozenset(
    {
        "L2-M03-BINDING-MISMATCH",
        "L2-M03-REFERENCE-INACTIVE",
        "L2-M03-IMMUTABLE-EVIDENCE-MISSING",
        "L2-M03-FILE-CHANGED",
        "L2-M03-UNSUPPORTED-FILE",
        "L2-M03-SIGNATURE-MISMATCH",
        "L2-M03-EMPTY-FILE",
        "L2-M03-OCR-NOT-AVAILABLE",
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

__all__ = [
    "STABLE_FAILURES",
    "BindingMismatch",
    "CheckpointMismatch",
    "ExtractionError",
    "FileChanged",
    "ParserTimeout",
    "SafetyLimitExceeded",
    "UnsupportedFile",
]
