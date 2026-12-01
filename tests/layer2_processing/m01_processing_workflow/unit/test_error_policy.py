from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    BudgetExceededError,
    StepRun,
    WorkflowPolicy,
)


def test_attempt_budget_is_bounded() -> None:
    step = StepRun(UUID(int=1), UUID(int=2), "node", state="READY", attempt=3)
    with pytest.raises(BudgetExceededError):
        step.claim(owner="worker", expires_at=datetime(2030, 1, 1, tzinfo=UTC), max_attempts=3)


def test_policy_rejects_nonpositive_budgets() -> None:
    with pytest.raises(ValueError, match="attempt budgets"):
        WorkflowPolicy("p", "1", "a" * 64, timedelta(seconds=1), timedelta(seconds=1), 0, 1)
    with pytest.raises(ValueError, match="time budgets"):
        WorkflowPolicy("p", "1", "a" * 64, timedelta(0), timedelta(seconds=1), 1, 1)
