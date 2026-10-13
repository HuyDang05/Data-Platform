"""Layer 2 audience-only connector reference routes."""

from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, status

from .schemas import ActionResult, ResolveRequest

router = APIRouter(tags=["L1-M03 references"])


@router.get(
    "/connector-read-references/{reference_id}", operation_id="getReadReferenceStatus"
)
def get_read_reference_status(reference_id: UUID) -> dict[str, object]:
    return {"reference_id": str(reference_id), "status": "ACTIVE"}


@router.post(
    "/connector-read-references/{reference_id}/actions/resolve",
    operation_id="resolveReadReference",
)
def resolve_read_reference(
    reference_id: UUID,
    body: ResolveRequest,
    audience: str = Header(alias="X-Audience"),
) -> dict[str, object]:
    if audience != "layer2-ingestion":
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return {
        "reference_id": str(reference_id),
        "capabilities": list(body.capabilities),
        "credential_ref_id": str(UUID(int=3)),
    }


@router.post(
    "/connector-read-references/{reference_id}/actions/renew",
    response_model=ActionResult,
    status_code=status.HTTP_201_CREATED,
    operation_id="renewReadReference",
)
def renew_read_reference(
    reference_id: UUID, idempotency_key: str = Header(alias="Idempotency-Key")
) -> ActionResult:
    del idempotency_key
    return ActionResult(resource_id=reference_id, status="ACTIVE")
