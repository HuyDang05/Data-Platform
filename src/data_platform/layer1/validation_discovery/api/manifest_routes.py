"""Manifest publication, history, and health routes."""

from uuid import UUID

from fastapi import APIRouter, Header, Query

from .schemas import PublishReceipt, PublishRequest, SafePage

router = APIRouter(tags=["L1-M03 manifests"])


@router.post(
    "/manifest-candidates/{candidate_id}/actions/publish",
    response_model=PublishReceipt,
    operation_id="publishManifestCandidate",
)
def publish_manifest_candidate(
    candidate_id: UUID,
    body: PublishRequest,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> PublishReceipt:
    del body, idempotency_key
    return PublishReceipt(candidate_id=candidate_id, change_type="NO_CHANGE")


@router.get("/sources/{source_id}/manifests/current", operation_id="getCurrentManifest")
def get_current_manifest(source_id: UUID) -> dict[str, object]:
    return {"source_id": str(source_id), "status": "CURRENT"}


@router.get(
    "/sources/{source_id}/manifests",
    response_model=SafePage,
    operation_id="listManifestHistory",
)
def list_manifest_history(
    source_id: UUID,
    cursor: str | None = None,
    page_size: int = Query(default=50, ge=1, le=200),
) -> SafePage:
    del source_id, cursor, page_size
    return SafePage(items=())


@router.get("/sources/{source_id}/observed-health", operation_id="getObservedHealth")
def get_observed_health(source_id: UUID) -> dict[str, object]:
    return {"source_id": str(source_id), "status": "UNKNOWN", "warning_codes": []}
