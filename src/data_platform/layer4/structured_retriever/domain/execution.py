"""Ephemeral structured-retrieval execution state."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import RetrievalStatus
from .values import ExecutionBudget, FullSnapshotBinding, StructuredDirective, VersionRef


class Necessity(StrEnum):
    REQUIRED = "REQUIRED"
    OPTIONAL = "OPTIONAL"


class FailureBehavior(StrEnum):
    FAIL_PLAN = "FAIL_PLAN"
    EMIT_PARTIAL_WARNING = "EMIT_PARTIAL_WARNING"


class ExecutionState(StrEnum):
    RECEIVED = "RECEIVED"
    CONTEXT_VALIDATED = "CONTEXT_VALIDATED"
    CAPABILITY_VALIDATED = "CAPABILITY_VALIDATED"
    CALL_STARTED = "CALL_STARTED"
    RESPONSE_RECEIVED = "RESPONSE_RECEIVED"
    TERMINAL = "TERMINAL"


_TRANSITIONS: dict[ExecutionState, frozenset[ExecutionState]] = {
    ExecutionState.RECEIVED: frozenset({ExecutionState.CONTEXT_VALIDATED}),
    ExecutionState.CONTEXT_VALIDATED: frozenset({ExecutionState.CAPABILITY_VALIDATED}),
    ExecutionState.CAPABILITY_VALIDATED: frozenset({ExecutionState.CALL_STARTED}),
    ExecutionState.CALL_STARTED: frozenset({ExecutionState.RESPONSE_RECEIVED}),
    ExecutionState.RESPONSE_RECEIVED: frozenset(),
    ExecutionState.TERMINAL: frozenset(),
}


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    request_id: str
    correlation_id: str
    plan_id: str
    step_id: str
    policy: VersionRef
    binding: FullSnapshotBinding
    directive: StructuredDirective
    budget: ExecutionBudget
    necessity: Necessity
    on_failure: FailureBehavior
    state: ExecutionState = ExecutionState.RECEIVED
    terminal_status: RetrievalStatus | None = None
    call_count: int = 0
    page_count: int = 0

    def __post_init__(self) -> None:
        if not all((self.request_id, self.correlation_id, self.plan_id, self.step_id)):
            raise ValueError("execution identity is incomplete")
        if (
            self.necessity is Necessity.REQUIRED
            and self.on_failure is not FailureBehavior.FAIL_PLAN
        ):
            raise ValueError("required retrieval must fail the plan")
        if (
            self.necessity is Necessity.OPTIONAL
            and self.on_failure is not FailureBehavior.EMIT_PARTIAL_WARNING
        ):
            raise ValueError("optional retrieval must emit a partial warning")
        if self.state is ExecutionState.TERMINAL and self.terminal_status is None:
            raise ValueError("terminal execution requires a status")
        if self.state is not ExecutionState.TERMINAL and self.terminal_status is not None:
            raise ValueError("non-terminal execution cannot carry a terminal status")
        if self.call_count not in {0, 1} or self.page_count not in {0, 1}:
            raise ValueError("initial profile permits one call and one page")
        if self.page_count > self.call_count:
            raise ValueError("a page cannot exist without a call")

    def transition(self, target: ExecutionState) -> ExecutionContext:
        if target not in _TRANSITIONS[self.state]:
            raise ValueError(f"invalid execution transition {self.state}->{target}")
        if target is ExecutionState.CALL_STARTED:
            return replace(self, state=target, call_count=1)
        if target is ExecutionState.RESPONSE_RECEIVED:
            return replace(self, state=target, page_count=1)
        return replace(self, state=target)

    def terminal(self, status: RetrievalStatus) -> ExecutionContext:
        return replace(self, state=ExecutionState.TERMINAL, terminal_status=status)


__all__ = ["ExecutionContext", "ExecutionState", "FailureBehavior", "Necessity"]
