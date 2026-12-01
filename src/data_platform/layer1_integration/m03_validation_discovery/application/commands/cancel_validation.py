"""First-terminal-wins validation cancellation."""

from datetime import datetime

from ...domain.runs import RunAggregate
from ...domain.values import RunState


def cancel_validation(run: RunAggregate, *, now: datetime) -> RunAggregate:
    return run.finish(RunState.CANCELLED, now=now, code="CANCELLED_BY_CALLER")


def expire_validation(run: RunAggregate, *, now: datetime) -> RunAggregate:
    return run.finish(RunState.EXPIRED, now=now, code="DEADLINE_EXPIRED")
