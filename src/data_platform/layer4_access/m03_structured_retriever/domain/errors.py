"""Safe framework-free errors and terminal outcomes owned by L4-M03."""

from dataclasses import dataclass
from enum import StrEnum


class RetrievalStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_MATCH = "NO_MATCH"
    ACCESS_DENIED = "ACCESS_DENIED"
    FILTER_UNSUPPORTED = "FILTER_UNSUPPORTED"
    SNAPSHOT_MISMATCH = "SNAPSHOT_MISMATCH"
    CURSOR_INVALID = "CURSOR_INVALID"
    DEPENDENCY_NOT_READY = "DEPENDENCY_NOT_READY"
    FAILED = "FAILED"
    INTEGRITY_FAILURE = "INTEGRITY_FAILURE"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    CANCELLED = "CANCELLED"


class ReasonCode(StrEnum):
    INVALID_CONTEXT = "L4_M03_INVALID_CONTEXT"
    INVALID_DIRECTIVE = "L4_M03_INVALID_DIRECTIVE"
    FILTER_UNSUPPORTED = "L4_M03_FILTER_UNSUPPORTED"
    CAPABILITY_NOT_READY = "L4_M03_CAPABILITY_NOT_READY"
    SNAPSHOT_MISMATCH = "L4_M03_SNAPSHOT_MISMATCH"
    CURSOR_INVALID = "L4_M03_CURSOR_INVALID"
    RESPONSE_INTEGRITY = "L4_M03_RESPONSE_INTEGRITY"
    ACCESS_DENIED = "L4_M03_ACCESS_DENIED"
    BUDGET_EXCEEDED = "L4_M03_BUDGET_EXCEEDED"
    DEADLINE_EXCEEDED = "L4_M03_DEADLINE_EXCEEDED"
    CANCELLED = "L4_M03_CANCELLED"
    DEPENDENCY_FAILURE = "L4_M03_DEPENDENCY_FAILURE"


class Retryability(StrEnum):
    NEVER = "NEVER"
    RETRY_SAME_CONTEXT = "RETRY_SAME_CONTEXT"
    RETRY_AFTER_DEPENDENCY_READY = "RETRY_AFTER_DEPENDENCY_READY"
    REPLAN_REQUIRED = "REPLAN_REQUIRED"


@dataclass(frozen=True, slots=True)
class StructuredRetrieverError(Exception):
    reason: ReasonCode
    message: str
    owner: str = "L4_M03"
    retryability: Retryability = Retryability.NEVER

    def __post_init__(self) -> None:
        if not self.message or len(self.message) > 256:
            raise ValueError("safe error message is invalid")
        if not self.owner or not self.owner.replace("_", "").isalnum():
            raise ValueError("error owner is invalid")

    def __str__(self) -> str:
        return self.message


class CapabilityError(StructuredRetrieverError):
    """A request cannot be proven safe against the advertised capability."""


class IntegrityError(StructuredRetrieverError):
    """A producer response contradicts the immutable execution context."""


__all__ = [
    "CapabilityError",
    "IntegrityError",
    "ReasonCode",
    "RetrievalStatus",
    "Retryability",
    "StructuredRetrieverError",
]
