"""Create discovery work from a recent exact validation."""

from __future__ import annotations

from datetime import datetime, timedelta

from ...domain.runs import RunAggregate
from ...domain.values import RunState
from ..models import RunRequest


def request_discovery(
    request: RunRequest,
    *,
    validation: RunAggregate,
    now: datetime,
) -> RunAggregate:
    if validation.state is not RunState.SUCCEEDED or validation.completed_at is None:
        raise ValueError("discovery requires a successful validation")
    if now - validation.completed_at > timedelta(seconds=900):
        raise ValueError("validation is older than 900 seconds")
    validation.snapshot.require_same(request.snapshot)
    return RunAggregate(request.run_id, request.snapshot)
