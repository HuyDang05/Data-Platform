"""Stable, payload-free M02 domain failures."""

from dataclasses import dataclass
from typing import Literal

FailureClass = Literal["RETRYABLE", "NON_RETRYABLE", "QUARANTINED", "REFERENCE_INACTIVE"]


@dataclass(frozen=True, slots=True)
class IngestionError(Exception):
    code: str
    classification: FailureClass

    def __str__(self) -> str:
        return self.code


class BindingError(IngestionError):
    def __init__(self, code: str = "L2-M02-BINDING-MISMATCH") -> None:
        super().__init__(code, "QUARANTINED")


class IngestionRouteNotImplemented(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED", "NON_RETRYABLE")


class ConflictError(IngestionError):
    def __init__(self, code: str = "L2-M02-EFFECT-CONFLICT") -> None:
        super().__init__(code, "QUARANTINED")


class ReferenceInactiveError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-REFERENCE-INACTIVE", "REFERENCE_INACTIVE")


class UnsupportedBsonError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-UNSUPPORTED-BSON", "QUARANTINED")


class PayloadLimitError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-PAYLOAD-LIMIT", "NON_RETRYABLE")


class PartialBatchError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-PARTIAL-BATCH", "RETRYABLE")


class PermissionDeniedError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-PERMISSION-DENIED", "NON_RETRYABLE")


class SourceUnavailableError(IngestionError):
    def __init__(self, code: str = "L2-M02-SOURCE-UNAVAILABLE") -> None:
        super().__init__(code, "RETRYABLE")


class CursorError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-CURSOR-INVALID", "QUARANTINED")


class ConcurrencyError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-CONCURRENCY-CONFLICT", "RETRYABLE")


class TransitionError(IngestionError):
    def __init__(self) -> None:
        super().__init__("L2-M02-TRANSITION-INVALID", "NON_RETRYABLE")


__all__ = [
    "BindingError",
    "ConcurrencyError",
    "ConflictError",
    "CursorError",
    "FailureClass",
    "IngestionError",
    "IngestionRouteNotImplemented",
    "PartialBatchError",
    "PayloadLimitError",
    "PermissionDeniedError",
    "ReferenceInactiveError",
    "SourceUnavailableError",
    "TransitionError",
    "UnsupportedBsonError",
]
