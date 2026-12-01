"""Closed, safe domain outcomes for L4-M06."""

from enum import StrEnum


class OutcomeStatus(StrEnum):
    SUCCEEDED_COMPLETE = "SUCCEEDED_COMPLETE"
    SUCCEEDED_PARTIAL = "SUCCEEDED_PARTIAL"
    NOT_FOUND = "NOT_FOUND"
    NOT_READY = "NOT_READY"
    DENIED = "DENIED"
    POLICY_FILTER_UNSUPPORTED = "POLICY_FILTER_UNSUPPORTED"
    SNAPSHOT_MISMATCH = "SNAPSHOT_MISMATCH"
    STALE_PIN = "STALE_PIN"
    REVOKED = "REVOKED"
    RECEIPT_NOT_COMPLETED = "RECEIPT_NOT_COMPLETED"
    REFERENCE_MISSING = "REFERENCE_MISSING"
    CHECKSUM_MISMATCH = "CHECKSUM_MISMATCH"
    STORE_UNAVAILABLE = "STORE_UNAVAILABLE"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    RETRY_WHOLE_REQUEST = "RETRY_WHOLE_REQUEST"


class DomainViolation(ValueError):
    """Invalid caller or producer data that must fail closed."""


class CapabilityUnavailable(DomainViolation):
    """A required public producer capability is unavailable."""


__all__ = ["CapabilityUnavailable", "DomainViolation", "OutcomeStatus"]
