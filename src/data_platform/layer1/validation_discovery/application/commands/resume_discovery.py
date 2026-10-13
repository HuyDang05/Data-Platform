"""Explicit partial discovery resume."""

from ...domain.runs import RunAggregate
from ...domain.values import RunSnapshot


def resume_discovery(run: RunAggregate, snapshot: RunSnapshot) -> RunAggregate:
    return run.resume_partial(snapshot=snapshot)
