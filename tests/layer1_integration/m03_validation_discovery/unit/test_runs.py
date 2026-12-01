from datetime import datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    InvalidTransition,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.runs import (
    RunAggregate,
    permits_active_run,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.values import (
    RunSnapshot,
    RunState,
)


@pytest.mark.unit
def test_claim_recovery_and_first_terminal_wins(snapshot: RunSnapshot, now: datetime) -> None:
    run = RunAggregate(UUID(int=10), snapshot)
    claimed = run.claim(owner="worker-a", now=now, expires_at=now + timedelta(seconds=1))
    with pytest.raises(InvalidTransition):
        claimed.claim(owner="worker-b", now=now, expires_at=now + timedelta(seconds=2))
    recovered = claimed.claim(
        owner="worker-b", now=now + timedelta(seconds=2), expires_at=now + timedelta(seconds=3)
    )
    assert recovered.attempt == 2
    completed = recovered.finish(RunState.SUCCEEDED, now=now + timedelta(seconds=3))
    assert completed.finish(RunState.CANCELLED, now=now + timedelta(seconds=4)) == completed
    assert permits_active_run(completed)


@pytest.mark.unit
def test_partial_resume_requires_exact_snapshot(snapshot: RunSnapshot, now: datetime) -> None:
    partial = RunAggregate(UUID(int=10), snapshot).finish(RunState.PARTIAL, now=now)
    assert partial.resume_partial(snapshot=snapshot).state is RunState.QUEUED
