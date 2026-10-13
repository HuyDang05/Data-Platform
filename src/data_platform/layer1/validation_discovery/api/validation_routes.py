"""Validation management routes."""

from uuid import UUID

from fastapi import APIRouter, Header, Response, status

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
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> AcceptedRun:
    del source_id, config_version_id, idempotency_key
    run_id = UUID(int=1)
    response.headers["Location"] = f"/api/v1/validation-runs/{run_id}"
    return AcceptedRun(run_id=run_id)


@router.get("/validation-runs/{run_id}", operation_id="getValidationRun")
def get_validation_run(run_id: UUID) -> dict[str, object]:
    return {"validation_run_id": str(run_id), "status": "QUEUED", "steps": []}


@router.post(
    "/validation-runs/{run_id}/actions/cancel",
    response_model=ActionResult,
    operation_id="cancelValidationRun",
)
def cancel_validation_run(
    run_id: UUID, idempotency_key: str = Header(alias="Idempotency-Key")
) -> ActionResult:
    del idempotency_key
    return ActionResult(resource_id=run_id, status="CANCELLED")
