"""Safe framework-free errors and terminal outcomes owned by L4-M04."""

from dataclasses import dataclass
from enum import StrEnum


class RetrievalStatus(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    NO_MATCH = "NO_MATCH"
    DENIED = "DENIED"
    NOT_READY = "NOT_READY"
    FAILED = "FAILED"
    PROFILE_MISMATCH = "PROFILE_MISMATCH"
    VISIBILITY_MISMATCH = "VISIBILITY_MISMATCH"
    QUERY_INVALID = "QUERY_INVALID"
    TENANT_MISMATCH = "TENANT_MISMATCH"
    POLICY_FILTER_UNSUPPORTED = "POLICY_FILTER_UNSUPPORTED"
    INTEGRITY_MISMATCH = "INTEGRITY_MISMATCH"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    CANCELLED = "CANCELLED"


class ReasonCode(StrEnum):
    INVALID_CONTEXT = "L4-M04-INVALID-CONTEXT"
    POLICY_FILTER_UNSUPPORTED = "L4-M04-POLICY-FILTER-UNSUPPORTED"
    PREPARATION_NOT_READY = "L4-M04-PREPARATION-NOT-READY"
    PROFILE_MISMATCH = "L4-M04-PROFILE-MISMATCH"
    QUERY_INVALID = "L4-M04-QUERY-INVALID"
    ACCESS_DENIED = "L4-M04-ACCESS-DENIED"
    TENANT_MISMATCH = "L4-M04-TENANT-MISMATCH"
    VISIBILITY_MISMATCH = "L4-M04-VISIBILITY-MISMATCH"
    RESPONSE_INTEGRITY = "L4-M04-RESPONSE-INTEGRITY"
    DEPENDENCY_FAILURE = "L4-M04-DEPENDENCY-FAILURE"
    DEADLINE_EXCEEDED = "L4-M04-DEADLINE-EXCEEDED"
    BUDGET_EXHAUSTED = "L4-M04-BUDGET-EXHAUSTED"
    CANCELLED = "L4-M04-CANCELLED"


class Retryability(StrEnum):
    NEVER = "NEVER"
    WITHIN_DEADLINE = "WITHIN_DEADLINE"
    AFTER_DEPENDENCY_READY = "AFTER_DEPENDENCY_READY"
    REPLAN_REQUIRED = "REPLAN_REQUIRED"


@dataclass(frozen=True, slots=True)
class SemanticRetrieverError(Exception):
    reason: ReasonCode
    message: str
    retryability: Retryability = Retryability.NEVER
    owner: str = "L4_M04"

    def __post_init__(self) -> None:
        if not self.message or len(self.message) > 256:
            raise ValueError("safe error message is invalid")

    def __str__(self) -> str:
        return self.message


class CapabilityError(SemanticRetrieverError):
    """The request cannot be proven safe under advertised capabilities."""


class IntegrityError(SemanticRetrieverError):
    """A dependency response contradicts immutable execution context."""


class DependencyError(SemanticRetrieverError):
    """A public dependency failed with an allowlisted safe category."""


__all__ = [
    "CapabilityError",
    "DependencyError",
    "IntegrityError",
    "ReasonCode",
    "RetrievalStatus",
    "Retryability",
    "SemanticRetrieverError",
]
