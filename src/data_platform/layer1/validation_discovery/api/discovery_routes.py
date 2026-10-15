"""Discovery management routes."""

from uuid import UUID

from fastapi import APIRouter, Header, Response, status

from .dependencies import WorkflowDependency
from .schemas import AcceptedRun, ActionResult

router = APIRouter(tags=["L1-M03 discovery"])


@router.post(
    "/sources/{source_id}/config-versions/{config_version_id}/discovery-runs",
    response_model=AcceptedRun,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="requestDiscovery",
)
def request_discovery(
    source_id: UUID,
    config_version_id: UUID,
    response: Response,
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> AcceptedRun:
    run_id = service.request_discovery(source_id, config_version_id, idempotency_key)
    response.headers["Location"] = f"/api/v1/discovery-runs/{run_id}"
    return AcceptedRun(run_id=run_id)


@router.get("/discovery-runs/{run_id}", operation_id="getDiscoveryRun")
def get_discovery_run(run_id: UUID, service: WorkflowDependency) -> dict[str, object]:
    return service.get_discovery(run_id)


@router.post(
    "/discovery-runs/{run_id}/actions/cancel",
    response_model=ActionResult,
    operation_id="cancelDiscoveryRun",
)
def cancel_discovery_run(
    run_id: UUID,
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> ActionResult:
    return ActionResult.model_validate(service.cancel_discovery(run_id, idempotency_key))


@router.post(
    "/discovery-runs/{run_id}/actions/resume",
    response_model=AcceptedRun,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="resumeDiscoveryRun",
)
def resume_discovery_run(
    run_id: UUID,
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> AcceptedRun:
    return AcceptedRun(run_id=service.resume_discovery(run_id, idempotency_key))
