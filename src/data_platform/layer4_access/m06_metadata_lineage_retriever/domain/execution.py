"""Request-local deterministic execution state and terminal results."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import OutcomeStatus


class ExecutionState(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATING_CONTEXT = "VALIDATING_CONTEXT"
    CHECKING_CAPABILITY = "CHECKING_CAPABILITY"
    MAPPING = "MAPPING"
    READING = "READING"
    VALIDATING_PRODUCER = "VALIDATING_PRODUCER"
    CLASSIFYING = "CLASSIFYING"
    PROJECTING = "PROJECTING"
    TERMINAL = "TERMINAL"


_ALLOWED = {
    ExecutionState.RECEIVED: {ExecutionState.VALIDATING_CONTEXT},
    ExecutionState.VALIDATING_CONTEXT: {
        ExecutionState.CHECKING_CAPABILITY,
        ExecutionState.TERMINAL,
    },
    ExecutionState.CHECKING_CAPABILITY: {ExecutionState.MAPPING, ExecutionState.TERMINAL},
    ExecutionState.MAPPING: {ExecutionState.READING, ExecutionState.TERMINAL},
    ExecutionState.READING: {ExecutionState.VALIDATING_PRODUCER, ExecutionState.TERMINAL},
    ExecutionState.VALIDATING_PRODUCER: {
        ExecutionState.CLASSIFYING,
        ExecutionState.PROJECTING,
        ExecutionState.TERMINAL,
    },
    ExecutionState.CLASSIFYING: {ExecutionState.TERMINAL},
    ExecutionState.PROJECTING: {ExecutionState.TERMINAL},
    ExecutionState.TERMINAL: set(),
}


@dataclass(frozen=True, slots=True)
class Execution:
    state: ExecutionState = ExecutionState.RECEIVED
    attempts: int = 0
    calls: int = 0
    pages: int = 0
    terminal_status: OutcomeStatus | None = None

    def move(self, state: ExecutionState) -> "Execution":
        if state not in _ALLOWED[self.state]:
            raise ValueError("invalid execution transition")
        return replace(self, state=state)

    def counted(
        self, *, attempt: bool = False, call: bool = False, page: bool = False
    ) -> "Execution":
        if self.state is ExecutionState.TERMINAL:
            raise ValueError("terminal execution is immutable")
        return replace(
            self,
            attempts=self.attempts + int(attempt),
            calls=self.calls + int(call),
            pages=self.pages + int(page),
        )

    def finish(self, status: OutcomeStatus) -> "Execution":
        if self.state is ExecutionState.TERMINAL:
            raise ValueError("terminal execution is immutable")
        return replace(self, state=ExecutionState.TERMINAL, terminal_status=status)


__all__ = ["Execution", "ExecutionState"]
