"""Create a durable validation request from exact upstream snapshots."""

from __future__ import annotations

from ...domain.runs import RunAggregate, permits_active_run
from ..authorization import authorize
from ..models import CommandResult, RunRequest
from ..ports.persistence import UnitOfWorkFactory
from ..ports.runtime import RuntimePort


class RequestValidation:
    def __init__(self, uow_factory: UnitOfWorkFactory, runtime: RuntimePort) -> None:
        self._uow_factory = uow_factory
        self._runtime = runtime

    def __call__(self, request: RunRequest) -> CommandResult:
        authorize(
            request.metadata.context,
            action="validate",
            resource_organization_id=request.snapshot.organization_id,
        )
        with self._uow_factory() as uow:
            if not permits_active_run(
                uow.runs.active_for_config(request.snapshot.config_version_id)
            ):
                raise ValueError("an active validation run already exists")
            run = RunAggregate(request.run_id, request.snapshot)
            uow.runs.add(run)
            uow.commit()
        self._runtime.wake("m03.validation", request.run_id)
        return CommandResult(202, {"run_id": str(request.run_id), "status": "QUEUED"})
