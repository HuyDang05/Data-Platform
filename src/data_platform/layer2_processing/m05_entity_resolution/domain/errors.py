"""Safe fail-closed M05 domain errors."""

from enum import StrEnum


class ErrorCode(StrEnum):
    INVALID_BINDING = "INVALID_BINDING"
    BOUNDED_WORK_EXCEEDED = "BOUNDED_WORK_EXCEEDED"
    STALE_REVIEW = "STALE_REVIEW"
    FATAL_CONFLICT = "FATAL_CONFLICT"
    STALE_REVISION = "STALE_REVISION"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    NOT_FOUND = "NOT_FOUND"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"


class EntityResolutionError(ValueError):
    def __init__(self, code: ErrorCode, *, retryable: bool = False) -> None:
        super().__init__(code.value)
        self.code = code
        self.retryable = retryable


__all__ = ["EntityResolutionError", "ErrorCode"]
