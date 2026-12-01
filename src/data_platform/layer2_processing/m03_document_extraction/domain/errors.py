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


__all__ = [
    "BindingMismatch",
    "CheckpointMismatch",
    "ExtractionError",
    "FileChanged",
    "ParserTimeout",
    "SafetyLimitExceeded",
    "UnsupportedFile",
]
