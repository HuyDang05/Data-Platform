"""Framework-free failures for the M01 domain kernel."""

from __future__ import annotations


class UnifiedAccessError(Exception):
    code = "L4_INTERNAL_ERROR"
    retryable = False


class InvariantViolation(UnifiedAccessError):
    code = "L4_INVALID_REQUEST"


class AccessDenied(UnifiedAccessError):
    code = "L4_ACCESS_DENIED"


class BudgetExceeded(UnifiedAccessError):
    code = "L4_BUDGET_EXCEEDED"


class DeadlineExceeded(UnifiedAccessError):
    code = "L4_DEADLINE_EXCEEDED"
    retryable = True


class Cancelled(UnifiedAccessError):
    code = "L4_DEADLINE_EXCEEDED"
    retryable = True


class DependencyUnavailable(UnifiedAccessError):
    code = "L4_STORE_UNAVAILABLE"
    retryable = True


class SnapshotUnavailable(UnifiedAccessError):
    code = "L4_SNAPSHOT_UNAVAILABLE"


class AuditUnavailable(UnifiedAccessError):
    code = "L4_AUDIT_UNAVAILABLE"
    retryable = True


__all__ = [
    "AccessDenied",
    "AuditUnavailable",
    "BudgetExceeded",
    "Cancelled",
    "DeadlineExceeded",
    "DependencyUnavailable",
    "InvariantViolation",
    "SnapshotUnavailable",
    "UnifiedAccessError",
]
