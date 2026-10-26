"""Stable framework-free failures for M01 orchestration."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WorkflowError(Exception):
    code: str
    category: str
    retryable: bool = False

    def __str__(self) -> str:
        return self.code


class QuarantineError(WorkflowError):
    def __init__(self, code: str) -> None:
        super().__init__(code=code, category="QUARANTINED")


class ConflictError(WorkflowError):
    def __init__(self, code: str = "L2-M01-REVISION-CONFLICT") -> None:
        super().__init__(code=code, category="CONFLICT")


class TransitionError(WorkflowError):
    def __init__(self, code: str = "L2-M01-INVALID-TRANSITION") -> None:
        super().__init__(code=code, category="NON_RETRYABLE")


class BudgetExceededError(WorkflowError):
    def __init__(self, code: str = "L2-M01-BUDGET-EXCEEDED") -> None:
        super().__init__(code=code, category="NON_RETRYABLE")


__all__ = [
    "BudgetExceededError",
    "ConflictError",
    "QuarantineError",
    "TransitionError",
    "WorkflowError",
]
