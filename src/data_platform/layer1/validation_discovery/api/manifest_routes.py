"""Manifest publication, history, and health routes."""

from uuid import UUID

from fastapi import APIRouter, Header, Query

from .dependencies import WorkflowDependency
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
    service: WorkflowDependency,
    idempotency_key: str = Header(alias="Idempotency-Key"),
) -> PublishReceipt:
    return PublishReceipt.model_validate(
        service.publish_candidate(
            candidate_id,
            body.config_version_id,
            body.acknowledge_breaking_change,
            idempotency_key,
        )
    )


@router.get("/sources/{source_id}/manifests/current", operation_id="getCurrentManifest")
def get_current_manifest(source_id: UUID, service: WorkflowDependency) -> dict[str, object]:
    return service.current_manifest(source_id)


@router.get(
    "/sources/{source_id}/manifests",
    response_model=SafePage,
    operation_id="listManifestHistory",
)
def list_manifest_history(
    source_id: UUID,
    service: WorkflowDependency,
    cursor: str | None = None,
    page_size: int = Query(default=50, ge=1, le=200),
) -> SafePage:
    return SafePage.model_validate(service.manifest_history(source_id, cursor, page_size))


@router.get("/sources/{source_id}/observed-health", operation_id="getObservedHealth")
def get_observed_health(source_id: UUID, service: WorkflowDependency) -> dict[str, object]:
    return service.observed_health(source_id)
