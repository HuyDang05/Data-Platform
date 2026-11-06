"""Bounded invocation accounting and uncertain-effect state."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import SemanticDomainError, SemanticErrorCode


class InvocationState(StrEnum):
    RESERVED = "RESERVED"
    RUNNING = "RUNNING"
    RESPONDED = "RESPONDED"
    FAILED = "FAILED"
    UNCERTAIN = "UNCERTAIN"


@dataclass(frozen=True, slots=True)
class InvocationBudget:
    agent_calls: int = 0
    journey_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    evidence_lookups: int = 0
    run_tokens: int = 0

    def reserve(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        evidence_lookups: int,
    ) -> InvocationBudget:
        if (
            input_tokens < 0
            or output_tokens < 0
            or evidence_lookups < 0
            or input_tokens > 4096
            or output_tokens > 1024
            or evidence_lookups > 2
        ):
            raise SemanticDomainError(SemanticErrorCode.BUDGET_EXCEEDED)
        next_budget = replace(
            self,
            agent_calls=self.agent_calls + 1,
            journey_calls=self.journey_calls + 1,
            input_tokens=self.input_tokens + input_tokens,
            output_tokens=self.output_tokens + output_tokens,
            evidence_lookups=self.evidence_lookups + evidence_lookups,
            run_tokens=self.run_tokens + input_tokens + output_tokens,
        )
        if (
            next_budget.agent_calls > 3
            or next_budget.journey_calls > 6
            or next_budget.input_tokens > 18000
            or next_budget.output_tokens > 6000
            or next_budget.evidence_lookups > 6
            or next_budget.run_tokens > 100000
        ):
            raise SemanticDomainError(SemanticErrorCode.BUDGET_EXCEEDED)
        return next_budget


@dataclass(frozen=True, slots=True)
class Invocation:
    invocation_id: str
    request_key: str
    generation: int
    state: InvocationState
    attempt_count: int
    budget: InvocationBudget

    def __post_init__(self) -> None:
        if len(self.request_key) != 64 or self.generation < 0:
            raise ValueError("invocation binding is invalid")
        if self.attempt_count < 0 or self.attempt_count > 3:
            raise ValueError("invocation attempt limit exceeded")


def mark_uncertain(invocation: Invocation) -> Invocation:
    if invocation.state not in {InvocationState.RUNNING, InvocationState.RESERVED}:
        raise SemanticDomainError(SemanticErrorCode.INVALID_TRANSITION)
    return replace(invocation, state=InvocationState.UNCERTAIN)


__all__ = [
    "Invocation",
    "InvocationBudget",
    "InvocationState",
    "mark_uncertain",
]
