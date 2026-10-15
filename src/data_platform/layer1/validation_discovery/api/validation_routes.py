"""Validation management routes."""

from uuid import UUID

from fastapi import APIRouter, Header, Response, status

from .dependencies import WorkflowDependency
from .schemas import AcceptedRun, ActionResult

router = APIRouter(tags=["L1-M03 validation"])


@router.post(
    "/sources/{source_id}/config-versions/{config_version_id}/validation-runs",
    response_model=AcceptedRun,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="requestValidation",
)
def request_validation(
    source_id: UUID,
    config_version_id: UUID,
    response: Response,
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> AcceptedRun:
    run_id = service.request_validation(source_id, config_version_id, idempotency_key)
    response.headers["Location"] = f"/api/v1/validation-runs/{run_id}"
    return AcceptedRun(run_id=run_id)


@router.get("/validation-runs/{run_id}", operation_id="getValidationRun")
def get_validation_run(run_id: UUID, service: WorkflowDependency) -> dict[str, object]:
    return service.get_validation(run_id)


@router.post(
    "/validation-runs/{run_id}/actions/cancel",
    response_model=ActionResult,
    operation_id="cancelValidationRun",
)
def cancel_validation_run(
    run_id: UUID,
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> ActionResult:
    return ActionResult.model_validate(service.cancel_validation(run_id, idempotency_key))
