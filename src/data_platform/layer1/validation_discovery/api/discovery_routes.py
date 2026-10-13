"""Discovery management routes."""

from uuid import UUID

from fastapi import APIRouter, Header, Response, status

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
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> AcceptedRun:
    del source_id, config_version_id, idempotency_key
    run_id = UUID(int=2)
    response.headers["Location"] = f"/api/v1/discovery-runs/{run_id}"
    return AcceptedRun(run_id=run_id)


@router.get("/discovery-runs/{run_id}", operation_id="getDiscoveryRun")
def get_discovery_run(run_id: UUID) -> dict[str, object]:
    return {
        "discovery_run_id": str(run_id),
        "status": "QUEUED",
        "coverage": {"accepted_pages": 0, "accepted_items": 0},
    }


@router.post(
    "/discovery-runs/{run_id}/actions/cancel",
    response_model=ActionResult,
    operation_id="cancelDiscoveryRun",
)
def cancel_discovery_run(
    run_id: UUID, idempotency_key: str = Header(alias="Idempotency-Key")
) -> ActionResult:
    del idempotency_key
    return ActionResult(resource_id=run_id, status="CANCELLED")


@router.post(
    "/discovery-runs/{run_id}/actions/resume",
    response_model=AcceptedRun,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="resumeDiscoveryRun",
)
def resume_discovery_run(
    run_id: UUID, idempotency_key: str = Header(alias="Idempotency-Key")
) -> AcceptedRun:
    del idempotency_key
    return AcceptedRun(run_id=run_id)
