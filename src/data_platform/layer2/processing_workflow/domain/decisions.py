"""Audit-safe orchestration decision value."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class OrchestrationDecision:
    decision_id: UUID
    organization_id: str
    run_id: UUID | None
    step_run_id: UUID | None
    kind: str
    outcome: str
    reason_code: str | None
    actor: str
    occurred_at: datetime
    correlation_id: UUID
    causation_id: UUID | None
    expected_revision: int | None = None
    actual_revision: int | None = None
    fencing_token: int | None = None


__all__ = ["OrchestrationDecision"]
