"""First-terminal-wins discovery cancellation and expiry."""

from datetime import datetime

from ...domain.runs import RunAggregate
from ...domain.values import RunState


def cancel_discovery(run: RunAggregate, *, now: datetime) -> RunAggregate:
    return run.finish(RunState.CANCELLED, now=now, code="CANCELLED_BY_CALLER")


def expire_discovery(run: RunAggregate, *, now: datetime) -> RunAggregate:
    return run.finish(RunState.EXPIRED, now=now, code="SNAPSHOT_OR_DEADLINE_EXPIRED")
