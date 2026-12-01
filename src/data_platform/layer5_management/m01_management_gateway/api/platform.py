"""Dashboard, connector catalog, platform health and Layer 3 status routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Layer3ResyncAccepted,
    Layer3ResyncRequest,
    Layer3StatusView,
    Page,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_capabilities import (
    project_layer2_capabilities,
)

from .dependencies import Layer2Service, Layer3Service, Service, _actor


def register_platform_routes(router: APIRouter) -> None:
    @router.get("/dashboard")
    def dashboard(
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.dashboard(organization_id)

    @router.get("/connectors", response_model=Page)
    def connectors(service: Service) -> Page:
        return Page(items=service.connectors())

    @router.get("/layer2/capabilities")
    def layer2_capabilities(service: Layer2Service) -> dict[str, object]:
        return project_layer2_capabilities(service.capability_snapshot())

    @router.get("/layer3/status", response_model=Layer3StatusView)
    def layer3_status(
        service: Layer3Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        correlation_id: Annotated[str, Header(alias="X-Correlation-ID")],
    ) -> Layer3StatusView:
        actor = _actor(principal_id, roles, frozenset({"OPERATOR", "AUDITOR", "DATA_STEWARD"}))
        return service.status(
            organization_id=organization_id,
            principal_id=actor,
            correlation_id=correlation_id,
        )

    @router.post("/layer3/resync", response_model=Layer3ResyncAccepted, status_code=202)
    def layer3_resync(
        service: Layer3Service,
        payload: Layer3ResyncRequest,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        correlation_id: Annotated[str, Header(alias="X-Correlation-ID")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> Layer3ResyncAccepted:
        actor = _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if not idempotency_key.strip() or len(idempotency_key) > 512:
            raise GatewayUnavailable("MANAGEMENT_INVALID_IDEMPOTENCY_KEY", "invalid key", 422)
        return service.resync(
            organization_id=organization_id,
            principal_id=actor,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            payload=payload,
        )

    @router.post("/layer2/m07/chunks/read")
    def m07_chunk_metadata(
        service: Layer2Service, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        from data_platform.layer2_processing.m07_chunking_embedding.public.v1.reader import (
            ExactChunkReadRequestV1,
        )

        return service.m07_chunk_metadata(ExactChunkReadRequestV1.model_validate(payload))

    @router.post("/layer2/m07/citations/resolve")
    def m07_citation_metadata(
        service: Layer2Service, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        from data_platform.layer2_processing.m07_chunking_embedding.public.v1.reader import (
            CitationResolveRequestV1,
        )

        return service.m07_citation_metadata(CitationResolveRequestV1.model_validate(payload))

    @router.post("/layer2/m07/embeddings/status")
    def m07_embedding_status(
        service: Layer2Service, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        from data_platform.layer2_processing.m07_chunking_embedding.public.v1.reader import (
            EmbeddingDescriptorReadRequestV1,
        )

        return service.m07_embedding_status(
            EmbeddingDescriptorReadRequestV1.model_validate(payload)
        )

    @router.get("/layer2/overview")
    def layer2_overview(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.overview(organization_id)

    # Deprecated: always empty; results live under semantic-enrichment / chunking-embedding.
    @router.get("/layer2/semantics", response_model=Page, deprecated=True)
    def layer2_semantics(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        page_size: int = Query(default=100, ge=1, le=200),
    ) -> Page:
        return Page(items=service.semantic_artifacts(organization_id, limit=page_size))

    # Deprecated: always empty; results live under semantic-enrichment / chunking-embedding.
    @router.get("/layer2/chunks", response_model=Page, deprecated=True)
    def layer2_chunks(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        page_size: int = Query(default=100, ge=1, le=200),
    ) -> Page:
        return Page(items=service.chunk_artifacts(organization_id, limit=page_size))

    @router.get("/layer2/platform-health")
    def layer2_platform_health(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.platform_health(organization_id)

    @router.get("/layer2/artifacts", response_model=Page)
    def layer2_artifacts(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        page_size: int = Query(default=100, ge=1, le=200),
    ) -> Page:
        return Page(items=service.publication_artifacts(organization_id, limit=page_size))

    @router.post("/layer2/operations/reconciliation", status_code=202)
    def reconcile_layer2_publication(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if not idempotency_key.strip():
            raise GatewayUnavailable("IDEMPOTENCY_KEY_REQUIRED", "idempotency key is required", 422)
        dry_run = bool(payload.get("dry_run", True))
        if not dry_run and payload.get("confirm") is not True:
            raise GatewayUnavailable(
                "OPERATION_CONFIRMATION_REQUIRED",
                "non-dry-run reconciliation requires confirm=true",
                422,
            )
        anomalies = service.reconcile_publication(
            organization_id,
            dry_run=dry_run,
            limit=int(payload.get("limit", 200)),
            actor_id=principal_id,
            idempotency_key=idempotency_key,
        )
        return {"dry_run": dry_run, "anomaly_count": len(anomalies), "anomalies": anomalies}

    @router.post("/layer2/operations/backups", status_code=201)
    def create_layer2_backup(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if not idempotency_key.strip():
            raise GatewayUnavailable("IDEMPOTENCY_KEY_REQUIRED", "idempotency key is required", 422)
        if payload.get("confirm") is not True:
            raise GatewayUnavailable(
                "OPERATION_CONFIRMATION_REQUIRED", "backup creation requires confirm=true", 422
            )
        return service.create_publication_backup(
            organization_id, actor_id=principal_id, idempotency_key=idempotency_key
        )

    @router.post("/layer2/operations/backups/{backup_id}/restore-drill", status_code=202)
    def run_layer2_restore_drill(
        backup_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if not idempotency_key.strip():
            raise GatewayUnavailable("IDEMPOTENCY_KEY_REQUIRED", "idempotency key is required", 422)
        if payload.get("confirm") is not True:
            raise GatewayUnavailable(
                "OPERATION_CONFIRMATION_REQUIRED", "restore drill requires confirm=true", 422
            )
        return service.run_restore_drill(
            organization_id,
            backup_id,
            actor_id=principal_id,
            idempotency_key=idempotency_key,
        )
