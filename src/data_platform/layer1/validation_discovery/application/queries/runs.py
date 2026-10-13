"""Organization-scoped run projections and allowed actions."""

from __future__ import annotations

from ...domain.runs import RunAggregate
from ...domain.values import RunState
from ..authorization import authorize
from ..models import AccessContext, SafeProjection


def project_run(run: RunAggregate, *, context: AccessContext) -> SafeProjection:
    authorize(
        context,
        action="read",
        resource_organization_id=run.snapshot.organization_id,
    )
    actions: list[str] = []
    if run.state in {RunState.QUEUED, RunState.RUNNING}:
        actions.append("cancel")
    if run.state is RunState.PARTIAL:
        actions.append("resume")
    return SafeProjection(
        run.snapshot.organization_id,
        run.run_id,
        {
            "status": run.state.value,
            "attempt": run.attempt,
            "terminal_code": run.terminal_code,
            "allowed_actions": actions,
        },
    )
