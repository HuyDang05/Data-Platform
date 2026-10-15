"""Layer 2 audience-only connector reference routes."""

from uuid import UUID

from fastapi import APIRouter, Header, status

from .dependencies import WorkflowDependency
from .schemas import ActionResult, ResolveRequest

router = APIRouter(tags=["L1-M03 references"])


@router.get("/connector-read-references/{reference_id}", operation_id="getReadReferenceStatus")
def get_read_reference_status(reference_id: UUID, service: WorkflowDependency) -> dict[str, object]:
    return service.reference_status(reference_id)


@router.post(
    "/connector-read-references/{reference_id}/actions/resolve",
    operation_id="resolveReadReference",
)
def resolve_read_reference(
    reference_id: UUID,
    body: ResolveRequest,
    service: WorkflowDependency,
    audience: str = Header(alias="X-Audience"),
) -> dict[str, object]:
    return service.resolve_reference(reference_id, body.capabilities, audience)


@router.post(
    "/connector-read-references/{reference_id}/actions/renew",
    response_model=ActionResult,
    status_code=status.HTTP_201_CREATED,
    operation_id="renewReadReference",
)
def renew_read_reference(
    reference_id: UUID,
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> ActionResult:
    return ActionResult.model_validate(service.renew_reference(reference_id, idempotency_key))
