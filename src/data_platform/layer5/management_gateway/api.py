"""L5-M01 browser-only management routes."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, Header, Query, Request
from fastapi.responses import JSONResponse

from data_platform.layer4.unified_access.public.v1 import KnowledgeQueryV1

from .api_v2 import router as layer2_quality_v2_router
from .application import GatewayService, GatewayUnavailable, Layer3OperationsFacade
from .audit_view import LAYERS, AuditExplorerFacade
from .contracts import (
    CommandRequest,
    Layer3ResyncAccepted,
    Layer3ResyncRequest,
    Layer3StatusView,
    LineageTraceRequest,
    Page,
)
from .domain import require_page_size
from .governance_view import GovernancePolicyFacade
from .knowledge_proxy import KnowledgeGatewayBridge
from .layer2_capabilities import project_layer2_capabilities
from .layer2_quality_runtime import Layer2QualityRuntime
from .layer2_runtime import Layer2ManagementFacade
from .normalized_output_preview import PREVIEW_MAX_PAGE_SIZE


def _service(request: Request) -> GatewayService:
    service = getattr(request.app.state, "management_gateway", None)
    if not isinstance(service, GatewayService):
        raise GatewayUnavailable("MANAGEMENT_NOT_COMPOSED", "management gateway is unavailable")
    return service


Service = Annotated[GatewayService, Depends(_service)]


def _layer2_service(request: Request) -> Layer2ManagementFacade:
    service = getattr(request.app.state, "layer2_management", None)
    if not isinstance(service, Layer2ManagementFacade):
        raise GatewayUnavailable(
            "LAYER2_RUNTIME_UNAVAILABLE", "Layer 2 runtime is not enabled", 503
        )
    return service


Layer2Service = Annotated[Layer2ManagementFacade, Depends(_layer2_service)]


def _layer3_service(request: Request) -> Layer3OperationsFacade:
    service = getattr(request.app.state, "layer3_operations", None)
    if not isinstance(service, Layer3OperationsFacade):
        raise GatewayUnavailable("LAYER3_M04_UNAVAILABLE", "Layer 3 catalog is unavailable", 503)
    return service


Layer3Service = Annotated[Layer3OperationsFacade, Depends(_layer3_service)]


_LAYER3_READ_ROLES = frozenset({"OPERATOR", "AUDITOR", "DATA_STEWARD"})
_KNOWLEDGE_ROLES = frozenset({"OPERATOR", "AUDITOR", "DATA_STEWARD", "REVIEWER"})


def _optional_layer2_events(request: Request) -> Callable[[str], dict[str, Any]] | None:
    service = getattr(request.app.state, "layer2_management", None)
    return service.review_decision_events if isinstance(service, Layer2ManagementFacade) else None


def _knowledge_bridge(request: Request) -> KnowledgeGatewayBridge:
    bridge = getattr(request.app.state, "knowledge_gateway", None)
    if not isinstance(bridge, KnowledgeGatewayBridge):
        raise GatewayUnavailable(
            "L4_RUNTIME_UNAVAILABLE", "Layer 4 knowledge bridge is not composed", 503
        )
    return bridge


def _actor(principal_id: str, roles: str, allowed_roles: frozenset[str]) -> str:
    role_set = {item.strip() for item in roles.split(",")}
    if not role_set.intersection(allowed_roles | {"ADMINISTRATOR", "PLATFORM_ADMIN"}):
        raise GatewayUnavailable("MANAGEMENT_FORBIDDEN", "required management role is missing", 403)
    return principal_id


def create_management_router() -> APIRouter:
    router = APIRouter(prefix="/api/management/v1", tags=["Management Gateway"])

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
    def layer2_capabilities(request: Request, service: Layer2Service) -> dict[str, object]:
        quality = getattr(request.app.state, "layer2_quality_runtime", None)
        quality_snapshot = (
            quality.capability_snapshot() if isinstance(quality, Layer2QualityRuntime) else None
        )
        return project_layer2_capabilities(service.capability_snapshot(), quality_snapshot)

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
        from data_platform.layer2.chunking_embedding.public.v1.reader import ExactChunkReadRequestV1

        return service.m07_chunk_metadata(ExactChunkReadRequestV1.model_validate(payload))

    @router.post("/layer2/m07/citations/resolve")
    def m07_citation_metadata(
        service: Layer2Service, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        from data_platform.layer2.chunking_embedding.public.v1.reader import (
            CitationResolveRequestV1,
        )

        return service.m07_citation_metadata(CitationResolveRequestV1.model_validate(payload))

    @router.post("/layer2/m07/embeddings/status")
    def m07_embedding_status(
        service: Layer2Service, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        from data_platform.layer2.chunking_embedding.public.v1.reader import (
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

    @router.get("/layer2/normalization/policies", response_model=Page)
    def normalization_policies(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_policies(organization_id))

    @router.post("/layer2/normalization/policies", status_code=201)
    def create_normalization_policy(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        service.create_normalization_policy(
            organization_id,
            str(payload.get("kind", "")),
            dict(payload.get("policy", {})),
            principal_id,
            str(payload.get("change_reason", "operator change")),
        )
        return {"state": "DRAFT"}

    @router.post(
        "/layer2/normalization/policies/{kind}/{policy_id}/versions/{version}/activate",
        status_code=202,
    )
    def activate_normalization_policy(
        kind: str,
        policy_id: str,
        version: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        service.activate_normalization_policy(organization_id, kind, policy_id, version)
        return {"state": "ACTIVE"}

    @router.get("/layer2/normalization/assignments", response_model=Page)
    def normalization_assignments(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_assignments(organization_id))

    @router.post("/layer2/normalization/assignments", status_code=201)
    def create_normalization_assignment(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, str], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        identity = service.assign_normalization_policy(organization_id, payload)
        return {"assignment_id": identity, "state": "ACTIVE"}

    @router.get("/layer2/normalization/schema-baselines", response_model=Page)
    def normalization_baselines(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_baselines(organization_id))

    @router.get("/layer2/normalization/observations", response_model=Page)
    def normalization_observations(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
        run_id: str | None = Query(default=None),
        source_id: str | None = Query(default=None),
        asset_id: str | None = Query(default=None),
        severity: str | None = Query(default=None),
    ) -> Page:
        items, next_cursor = service.normalization_observations(
            organization_id,
            cursor=cursor,
            limit=page_size,
            run_id=run_id,
            source_id=source_id,
            asset_id=asset_id,
            severity=severity,
        )
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/layer2/normalization/duplicate-groups", response_model=Page)
    def normalization_duplicate_groups(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_duplicate_groups(organization_id))

    @router.post(
        "/layer2/normalization/schema-baselines/{baseline_id}/actions/{action}",
        status_code=202,
    )
    def decide_normalization_baseline(
        baseline_id: str,
        action: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        service.decide_normalization_baseline(organization_id, baseline_id, action)
        return {"baseline_id": baseline_id, "state": action.upper()}

    @router.get("/layer2/entity-resolution/policies", response_model=Page)
    def entity_resolution_policies(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_policies(organization_id))

    @router.get("/layer2/entity-resolution/readiness")
    def entity_resolution_readiness(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_resolution_readiness(organization_id)

    @router.get("/layer2/entity-resolution/explorer/summary")
    def entity_explorer_summary(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_explorer_summary(organization_id)

    @router.get("/layer2/entity-resolution/explorer/entities")
    def entity_explorer_entities(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        entity_type: str | None = Query(default=None, max_length=64),
        q: str | None = Query(default=None, max_length=200),
        facet: str | None = Query(default=None, max_length=32),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=25, ge=1, le=100),
    ) -> dict[str, Any]:
        return service.entity_explorer_entities(
            organization_id,
            entity_type=entity_type,
            query=q,
            facet=facet,
            offset=offset,
            limit=limit,
        )

    @router.get("/layer2/entity-resolution/explorer/entities/{entity_id}")
    def entity_explorer_entity(
        entity_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_explorer_entity(organization_id, entity_id)

    @router.get("/layer2/entity-resolution/explorer/reviews")
    def entity_explorer_reviews(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
        status: str | None = Query(default=None, pattern="^(PENDING|APPROVED|REJECTED|MIXED)$"),
    ) -> dict[str, Any]:
        return service.entity_explorer_reviews(
            organization_id, offset=offset, limit=limit, review_status=status
        )

    @router.post("/layer2/entity-resolution/reviews/{review_requirement_id}/decision")
    def decide_entity_review(
        review_requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR", "REVIEWER"}))
        action = payload.get("action")
        note = payload.get("note")
        if not isinstance(action, str) or (note is not None and not isinstance(note, str)):
            raise GatewayUnavailable(
                "L2-M05-REVIEW-ACTION-INVALID", "action must be APPROVE or REJECT", 422
            )
        return service.decide_entity_review(
            organization_id,
            review_requirement_id,
            action=action.upper(),
            actor_id=principal_id,
            note=note,
        )

    @router.get("/layer2/semantic-enrichment/readiness")
    def semantic_enrichment_readiness(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.semantic_enrichment_readiness(organization_id)

    @router.get("/layer2/semantic-enrichment/progress")
    def semantic_enrichment_progress(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.semantic_enrichment_progress(organization_id)

    @router.get("/layer2/semantic-enrichment/summary")
    def semantic_enrichment_summary(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.semantic_enrichment_summary(organization_id)

    @router.get("/layer2/semantic-enrichment/artifacts")
    def semantic_enrichment_artifacts(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        kind: str | None = Query(default=None, max_length=64),
        disposition: str | None = Query(default=None, max_length=32),
        key: str | None = Query(default=None, max_length=256),
        subject: str | None = Query(default=None, max_length=128),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=25, ge=1, le=100),
    ) -> dict[str, Any]:
        return service.semantic_enrichment_artifacts(
            organization_id,
            kind=kind,
            disposition=disposition,
            key_prefix=key,
            subject_id=subject,
            offset=offset,
            limit=limit,
        )

    @router.get("/layer2/semantic-enrichment/profiles/search")
    def semantic_profile_search(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        q: str = Query(min_length=1, max_length=200),
    ) -> dict[str, Any]:
        return service.semantic_profile_search(organization_id, q)

    @router.get("/layer2/semantic-enrichment/profiles/entities/{entity_id}")
    def semantic_entity_profile(
        entity_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.semantic_entity_profile(organization_id, entity_id)

    @router.get("/layer2/semantic-enrichment/profiles/documents/{asset_id}")
    def semantic_document_profile(
        asset_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.semantic_document_profile(organization_id, asset_id)

    @router.post("/layer2/semantic-enrichment/actions/start", status_code=202)
    def start_semantic_enrichment(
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
        raw_run_ids = payload.get("run_ids")
        if not isinstance(raw_run_ids, list) or not all(
            isinstance(item, str) for item in raw_run_ids
        ):
            raise GatewayUnavailable(
                "L2-M06-RUNS-REQUIRED", "run_ids must be a list of strings", 422
            )
        refresh = payload.get("refresh_entity_resolution", False)
        if not isinstance(refresh, bool):
            raise GatewayUnavailable(
                "L2-M06-INVALID-REQUEST", "refresh_entity_resolution must be a boolean", 422
            )
        return service.start_semantic_enrichment(
            organization_id, tuple(raw_run_ids), refresh_entity_resolution=refresh
        )

    @router.get("/layer2/chunking-embedding/readiness")
    def chunking_embedding_readiness(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.chunking_embedding_readiness(organization_id)

    @router.get("/layer2/chunking-embedding/progress")
    def chunking_embedding_progress(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.chunking_embedding_progress(organization_id)

    @router.get("/layer2/chunking-embedding/summary")
    def chunking_embedding_summary(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.chunking_embedding_summary(organization_id)

    @router.get("/layer2/chunking-embedding/documents")
    def chunking_embedding_documents(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        q: str | None = Query(default=None, max_length=200),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=25, ge=1, le=200),
    ) -> dict[str, Any]:
        return service.chunking_embedding_documents(
            organization_id, q=q, offset=offset, limit=limit
        )

    @router.get("/layer2/chunking-embedding/chunk-sets/{chunk_set_id}")
    def chunking_embedding_chunk_set(
        chunk_set_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.chunking_embedding_chunk_set(organization_id, chunk_set_id)

    @router.get("/layer2/chunking-embedding/chunks/{chunk_id}")
    def chunking_embedding_chunk(
        chunk_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.chunking_embedding_chunk(organization_id, chunk_id)

    @router.get("/layer2/chunking-embedding/search")
    def chunking_embedding_search(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        q: str = Query(min_length=1, max_length=1000),
        mode: str = Query(default="LEXICAL", pattern="^(LEXICAL|DENSE|HYBRID)$"),
        limit: int = Query(default=10, ge=1, le=50),
    ) -> dict[str, Any]:
        return service.search_chunks(organization_id, q, mode=mode, limit=limit)

    @router.post("/layer2/chunking-embedding/actions/start", status_code=202)
    def start_chunking_embedding(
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
        raw_run_ids = payload.get("run_ids")
        if not isinstance(raw_run_ids, list) or not all(
            isinstance(item, str) for item in raw_run_ids
        ):
            raise GatewayUnavailable(
                "L2-M07-RUNS-REQUIRED", "run_ids must be a list of strings", 422
            )
        return service.start_chunking_embedding(organization_id, tuple(raw_run_ids))

    @router.post("/layer2/chunking-embedding/actions/build-index", status_code=202)
    def build_chunking_embedding_index(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        return service.build_chunking_embedding_sets(organization_id)

    @router.get("/layer2/quality-review/readiness")
    def quality_review_readiness(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_review_readiness(organization_id)

    @router.post("/layer2/quality-review/actions/start", status_code=202)
    def start_quality_review(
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
        raw_run_ids = payload.get("run_ids")
        if not isinstance(raw_run_ids, list) or not all(
            isinstance(item, str) for item in raw_run_ids
        ):
            raise GatewayUnavailable(
                "L2-M08-RUNS-REQUIRED", "run_ids must be a list of strings", 422
            )
        return service.start_quality_review(organization_id, tuple(raw_run_ids))

    @router.get("/layer2/quality-review/reports")
    def quality_reports(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_reports(organization_id)

    @router.get("/layer2/quality-review/reports/{report_id}")
    def quality_report(
        report_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_report(organization_id, report_id)

    @router.get("/layer2/quality-review/reports/{report_id}/documents/{asset_id}")
    def quality_document_results(
        report_id: str,
        asset_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_document_results(organization_id, report_id, asset_id)

    @router.get("/layer2/quality-review/manifests/{manifest_id}")
    def quality_manifest(
        manifest_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        entries_per_group: Annotated[int, Query(ge=1, le=500)] = 50,
    ) -> dict[str, Any]:
        return service.quality_manifest(
            organization_id, manifest_id, entries_per_group=entries_per_group
        )

    @router.get("/layer2/quality-review/review-items")
    def quality_review_items(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        state: Annotated[str | None, Query(pattern="^(OPEN|DECIDED)$")] = None,
        asset_id: Annotated[str | None, Query(max_length=128)] = None,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> dict[str, Any]:
        return service.quality_review_requirements(
            organization_id, state=state, asset_id=asset_id, offset=offset, limit=limit
        )

    @router.get("/layer2/quality-review/review-items/{requirement_id}")
    def quality_review_item(
        requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_review_detail(organization_id, requirement_id)

    @router.post("/layer2/quality-review/review-items/{requirement_id}/decision")
    def decide_quality_review_item(
        requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        actor = _actor(principal_id, roles, frozenset({"REVIEWER", "DATA_STEWARD"}))
        action = payload.get("action")
        reason = payload.get("reason")
        if action not in {"APPROVE", "REJECT"} or not isinstance(reason, str):
            raise GatewayUnavailable(
                "L2-M08-ACTION-NOT-SUPPORTED", "action must be APPROVE or REJECT with a reason", 422
            )
        return service.decide_quality_review(
            organization_id, requirement_id, action=action, reason=reason, actor_id=actor
        )

    @router.post("/layer2/quality-review/review-items/{requirement_id}/reconcile")
    def reconcile_quality_review_item(
        requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"REVIEWER", "DATA_STEWARD", "OPERATOR"}))
        return service.reconcile_quality_review(organization_id, requirement_id)

    @router.get("/layer2/entity-resolution/progress")
    def entity_resolution_progress(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_resolution_progress(organization_id)

    @router.post("/layer2/entity-resolution/actions/start", status_code=202)
    def start_entity_resolution(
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
        raw_run_ids = payload.get("run_ids")
        if not isinstance(raw_run_ids, list) or not all(
            isinstance(item, str) for item in raw_run_ids
        ):
            raise GatewayUnavailable(
                "L2-M05-RUN-IDS-REQUIRED", "run_ids must be a list of strings", 422
            )
        return service.start_entity_resolution(organization_id, tuple(raw_run_ids))

    @router.post("/layer2/entity-resolution/policies", status_code=201)
    def create_entity_resolution_policy(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        identity = service.create_resolution_policy(organization_id, payload, principal_id)
        return {"identity": identity, "state": "DRAFT"}

    @router.get("/layer2/entity-resolution/policies/{policy_id}/versions", response_model=Page)
    def entity_resolution_policy_versions(
        policy_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_policy_versions(organization_id, policy_id))

    @router.post(
        "/layer2/entity-resolution/policies/{policy_id}/versions/{policy_version}/activate",
        status_code=202,
    )
    def activate_entity_resolution_policy(
        policy_id: str,
        policy_version: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        identity = service.activate_resolution_policy(organization_id, policy_id, policy_version)
        return {"identity": identity, "state": "REVIEW_ONLY"}

    @router.get("/layer2/entity-resolution/assignments", response_model=Page)
    def entity_resolution_assignments(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_assignments(organization_id))

    @router.post("/layer2/entity-resolution/assignments", status_code=201)
    def create_entity_resolution_assignment(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        assignment_id = service.create_resolution_assignment(organization_id, payload)
        return {"assignment_id": assignment_id, "state": "ACTIVE"}

    @router.get("/layer2/entity-resolution/promotions", response_model=Page)
    def entity_resolution_promotions(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_promotions(organization_id))

    @router.get("/layer2/entity-resolution/gold-fixtures", response_model=Page)
    def entity_resolution_gold_fixtures(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_gold_fixtures(organization_id))

    @router.post("/layer2/entity-resolution/gold-fixtures", status_code=201)
    def create_entity_resolution_gold_fixture(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        checksum = service.create_resolution_gold_fixture(organization_id, payload)
        return {"fixture_checksum": checksum, "state": "REGISTERED"}

    @router.post("/layer2/entity-resolution/promotions", status_code=201)
    def promote_entity_resolution_segment(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        promotion_id = service.promote_resolution_segment(organization_id, payload, principal_id)
        return {"promotion_id": promotion_id, "state": str(payload.get("state", ""))}

    @router.post("/layer2/entity-resolution/evaluations", status_code=201)
    def evaluate_entity_resolution_policy(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        return service.evaluate_resolution_policy(organization_id, payload)

    @router.get("/layer2/entity-resolution/{collection}", response_model=Page)
    def entity_resolution_collection(
        collection: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> Page:
        return Page(
            items=service.resolution_collection(organization_id, collection, limit=page_size)
        )

    @router.get("/layer2/entity-resolution/candidates/{candidate_id}")
    def entity_resolution_candidate(
        candidate_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.resolution_candidate(organization_id, candidate_id)

    @router.get("/layer2/runs", response_model=Page)
    def layer2_runs(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> Page:
        items, next_cursor = service.runs(organization_id, cursor=cursor, limit=page_size)
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/layer2/runs/{run_id}")
    def layer2_run(
        run_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.run(organization_id, run_id)

    @router.get("/layer2/runs/{run_id}/steps", response_model=Page)
    def layer2_steps(
        run_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
        module: str | None = Query(default=None),
        state: str | None = Query(default=None),
        asset_id: str | None = Query(default=None),
    ) -> Page:
        items, next_cursor = service.step_page(
            organization_id,
            run_id,
            cursor=cursor,
            limit=page_size,
            module=module,
            state=state,
            asset_id=asset_id,
        )
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/layer2/runs/{run_id}/assets", response_model=Page)
    def layer2_assets(
        run_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
        state: str | None = Query(default=None),
        module: str | None = Query(default=None),
    ) -> Page:
        items, next_cursor = service.asset_page(
            organization_id,
            run_id,
            cursor=cursor,
            limit=page_size,
            state=state,
            module=module,
        )
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/layer2/runs/{run_id}/outputs", response_model=Page)
    def layer2_outputs(
        run_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
        module: str | None = Query(default=None),
        asset_id: str | None = Query(default=None),
    ) -> Page:
        items, next_cursor = service.output_page(
            organization_id,
            run_id,
            cursor=cursor,
            limit=page_size,
            module=module,
            asset_id=asset_id,
        )
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/layer2/runs/{run_id}/outputs/{artifact_id}/normalized-outputs")
    def layer2_normalized_outputs(
        run_id: str,
        artifact_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None, max_length=4096),
        page_size: int = Query(default=25, ge=1, le=PREVIEW_MAX_PAGE_SIZE),
        include_source: bool = Query(default=False),
    ) -> dict[str, Any]:
        return service.normalized_output_page(
            organization_id,
            run_id,
            artifact_id,
            cursor=cursor,
            limit=page_size,
            include_source=include_source,
        )

    @router.get("/layer2/runs/{run_id}/outputs/{artifact_id}/normalized-summary")
    def layer2_normalized_summary(
        run_id: str,
        artifact_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.normalized_output_summary(organization_id, run_id, artifact_id)

    @router.post("/layer2/manifests/{manifest_id}/actions/process", status_code=202)
    def layer2_process_manifest(
        manifest_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if not idempotency_key.strip():
            raise GatewayUnavailable(
                "MANAGEMENT_INVALID_IDEMPOTENCY_KEY", "idempotency key is required", 422
            )
        return service.process_manifest(organization_id, manifest_id)

    @router.post("/layer2/runs/{run_id}/actions/{action}", status_code=202)
    def layer2_control_run(
        run_id: str,
        action: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if action not in {"retry", "restart", "cancel"}:
            raise GatewayUnavailable("MANAGEMENT_ACTION_INVALID", "invalid action", 422)
        return service.control(organization_id, run_id, action, principal_id)

    @router.delete("/layer2/runs/{run_id}")
    def layer2_delete_process(
        run_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        return service.delete_process(organization_id, run_id, principal_id)

    @router.get("/layer2/entities", response_model=Page)
    def layer2_entities(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        page_size: int = Query(default=50, ge=1, le=200),
        include_history: bool = Query(default=False),
    ) -> Page:
        return Page(
            items=service.entities(
                organization_id, limit=page_size, include_history=include_history
            )
        )

    @router.get("/layer2/entities/{entity_id}/versions", response_model=Page)
    def layer2_entity_versions(
        entity_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.entity_versions(organization_id, entity_id))

    @router.get("/layer2/entities/{entity_id}")
    def layer2_entity(
        entity_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity(organization_id, entity_id)

    @router.get("/connectors/{connector_key}")
    def connector(connector_key: str, service: Service) -> dict[str, Any]:
        return service.connector(connector_key)

    @router.get("/sources", response_model=Page)
    def sources(
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        page_size: int = Query(default=50, ge=1, le=200),
        cursor: str | None = Query(default=None),
    ) -> Page:
        items, cursor = service.sources(
            organization_id,
            principal_id,
            frozenset(item.strip() for item in roles.split(",") if item.strip()),
            page_size,
            cursor,
        )
        return Page(items=items, next_cursor=cursor)

    @router.post("/sources", status_code=201)
    def create_source(
        service: Service,
        body: Annotated[dict[str, Any], Body()],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")] = "",
    ) -> JSONResponse:
        if not idempotency_key.strip():
            raise GatewayUnavailable(
                "MANAGEMENT_INVALID_IDEMPOTENCY_KEY", "idempotency key is required", 422
            )
        actor = _actor(principal_id, roles, frozenset({"OPERATOR"}))
        created = service.create_source(
            {
                **body,
                "organization_id": organization_id,
                "requested_by": actor,
                "roles": roles,
                "idempotency_key": idempotency_key,
            }
        )
        return JSONResponse(
            created,
            status_code=201,
            headers={"Location": f"/api/management/v1/sources/{created['source_id']}"},
        )

    @router.get("/sources/{source_id}")
    def source(
        source_id: str,
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.source(source_id, organization_id)

    @router.post("/sources/{source_id}/actions/{kind}", status_code=202)
    def request_run(
        source_id: str,
        kind: str,
        service: Service,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> JSONResponse:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if kind not in {"validate", "discover"} or not idempotency_key.strip():
            raise GatewayUnavailable("MANAGEMENT_ACTION_INVALID", "invalid run action", 422)
        run = service.request_run(
            source_id,
            kind,
            {
                "organization_id": organization_id,
                "principal_id": principal_id,
                "roles": roles,
                "idempotency_key": idempotency_key,
            },
        )
        location = f"/api/management/v1/runs/{run['run_id']}"
        return JSONResponse(
            run, status_code=202, headers={"Location": location, "Retry-After": "1"}
        )

    @router.get("/runs/{run_id}")
    def run(
        run_id: str,
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.run(run_id, organization_id)

    @router.get("/runs", response_model=Page)
    def runs(
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        items, cursor = service.page("runs", organization_id)
        return Page(items=items, next_cursor=cursor)

    @router.post("/runs/{run_id}/actions/cancel")
    def cancel_run(
        run_id: str,
        service: Service,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        return service.cancel_run(run_id, organization_id)

    @router.post("/runs/{run_id}/actions/retry", status_code=202)
    def retry_run(
        run_id: str,
        service: Service,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> JSONResponse:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        run = service.retry_run(run_id, organization_id)
        location = f"/api/management/v1/runs/{run['run_id']}"
        return JSONResponse(
            run, status_code=202, headers={"Location": location, "Retry-After": "1"}
        )

    @router.get("/assets", response_model=Page)
    def assets(
        service: Service, organization_id: Annotated[str, Header(alias="X-Organization-ID")]
    ) -> Page:
        items, cursor = service.page("assets", organization_id)
        return Page(items=items, next_cursor=cursor)

    @router.get("/assets/{asset_id}")
    def asset(
        asset_id: str,
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.asset(asset_id, organization_id)

    @router.get("/candidates", response_model=Page)
    def candidates(
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> Page:
        items, next_cursor = service.page(
            "candidates", organization_id, cursor=cursor, page_size=page_size
        )
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/candidates/{candidate_id}")
    def candidate(
        candidate_id: str,
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.candidate(candidate_id, organization_id)

    @router.post("/candidates/{candidate_id}/assets/{asset_id}/review")
    def review_asset(
        candidate_id: str,
        asset_id: str,
        service: Service,
        body: Annotated[dict[str, Any], Body()],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        correlation_id: Annotated[str | None, Header(alias="X-Correlation-ID")] = None,
    ) -> dict[str, Any]:
        return service.review_asset(
            candidate_id,
            asset_id,
            {**body, "organization_id": organization_id, "correlation_id": correlation_id},
            _actor(principal_id, roles, frozenset({"APPROVER", "DATA_STEWARD"})),
        )

    @router.post("/candidates/{candidate_id}/actions/{action}")
    def candidate_action(
        candidate_id: str,
        action: str,
        request: Request,
        service: Service,
        body: Annotated[dict[str, Any], Body()],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")] = "",
        correlation_id: Annotated[str | None, Header(alias="X-Correlation-ID")] = None,
    ) -> dict[str, Any]:
        actor = _actor(principal_id, roles, frozenset({"APPROVER", "DATA_STEWARD"}))
        if action == "publish":
            if not idempotency_key.strip():
                raise GatewayUnavailable(
                    "MANAGEMENT_INVALID_IDEMPOTENCY_KEY", "idempotency key is required", 422
                )
            result = service.publish_candidate(
                candidate_id,
                {**body, "organization_id": organization_id, "correlation_id": correlation_id},
                actor,
                idempotency_key,
            )
            layer2 = getattr(request.app.state, "layer2_management", None)
            if isinstance(layer2, Layer2ManagementFacade):
                with suppress(Exception):
                    layer2.process_manifest(organization_id, str(result["manifest_id"]))
            return result
        if action not in {"approve", "reject", "request-changes"}:
            raise GatewayUnavailable("MANAGEMENT_ACTION_INVALID", "invalid candidate action", 422)
        return service.decide_candidate(
            candidate_id,
            action.replace("-", "_").upper(),
            {**body, "organization_id": organization_id, "correlation_id": correlation_id},
            actor,
        )

    @router.get("/sources/{source_id}/manifests", response_model=Page)
    def manifests(
        source_id: str,
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        items, cursor = service.manifests(source_id, organization_id)
        return Page(items=items, next_cursor=cursor)

    @router.get("/manifests/{manifest_id}/handoff")
    def handoff(
        manifest_id: str,
        service: Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.handoff(manifest_id, organization_id)

    @router.get("/audit")
    def audit(
        request: Request,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        correlation_id: Annotated[str | None, Query(max_length=64)] = None,
        layer: Annotated[str | None, Query(max_length=32, pattern=r"^L[124](,L[124])*$")] = None,
        resource: Annotated[str | None, Query(max_length=128)] = None,
        since: Annotated[datetime | None, Query()] = None,
        cursor: Annotated[str | None, Query(max_length=256)] = None,
        page_size: Annotated[int, Query(ge=1, le=200)] = 100,
    ) -> dict[str, Any]:
        """Newest-first audit across Layer 1, Layer 2 review decisions and Layer 4 access."""
        explorer = AuditExplorerFacade(
            getattr(request.app.state, "management_gateway", None),
            layer2_events=_optional_layer2_events(request),
            layer4_audit=getattr(request.app.state, "layer4_audit", None),
        )
        return explorer.events(
            organization_id,
            correlation_id=correlation_id,
            layers=frozenset(layer.split(",")) if layer else LAYERS,
            resource=resource,
            since=since,
            cursor=cursor,
            limit=page_size,
        )

    @router.get("/catalog/manifests")
    def catalog_manifests(
        request: Request,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        correlation_id: Annotated[str | None, Header(alias="X-Correlation-ID")] = None,
    ) -> dict[str, Any]:
        """Published M08 manifests per scope, with the Layer 2 and Layer 3 (L3-M04) heads."""
        catalog = service.quality_catalog(organization_id)
        layer3 = getattr(request.app.state, "layer3_operations", None)
        role_set = {item.strip() for item in roles.split(",")}
        layer3_state = "NOT_CONFIGURED"
        heads: dict[str, dict[str, Any]] = {}
        if isinstance(layer3, Layer3OperationsFacade):
            if role_set & (_LAYER3_READ_ROLES | {"ADMINISTRATOR", "PLATFORM_ADMIN"}):
                heads = layer3.heads(
                    organization_id=organization_id,
                    principal_id=principal_id,
                    correlation_id=correlation_id or str(uuid4()),
                    scope_keys=tuple(item["scope_key"] for item in catalog["items"]),
                )
                layer3_state = "CONNECTED"
            else:
                layer3_state = "FORBIDDEN"
        for item in catalog["items"]:
            item["layer3_head"] = heads.get(item["scope_key"])
        return {**catalog, "layer3": layer3_state}

    @router.post("/layer3/lineage")
    def layer3_lineage(
        service: Layer3Service,
        payload: LineageTraceRequest,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        correlation_id: Annotated[str | None, Header(alias="X-Correlation-ID")] = None,
    ) -> dict[str, Any]:
        """Read-only bounded lineage trace over L3-M04 (no store payloads)."""
        actor = _actor(principal_id, roles, _LAYER3_READ_ROLES)
        return service.lineage(
            organization_id=organization_id,
            principal_id=actor,
            correlation_id=correlation_id or str(uuid4()),
            request=payload,
        )

    @router.get("/governance/access-policies")
    def governance_access_policies(
        request: Request,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        """L4-M08 access policy snapshot(s) visible to this organization (read only)."""
        facade = getattr(request.app.state, "governance_policies", None)
        if not isinstance(facade, GovernancePolicyFacade):
            raise GatewayUnavailable(
                "L4_M08_POLICY_UNAVAILABLE", "access policy reader is not composed", 503
            )
        return facade.access_policies(organization_id)

    @router.get("/knowledge/capabilities")
    def knowledge_capabilities(
        request: Request,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        actor = _actor(principal_id, roles, _KNOWLEDGE_ROLES)
        return _knowledge_bridge(request).capabilities(actor)

    @router.post("/knowledge/query")
    async def knowledge_query(
        request: Request,
        body: KnowledgeQueryV1,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        """Governed L4-M01 query on behalf of the Control Plane operator (server principal)."""
        actor = _actor(principal_id, roles, _KNOWLEDGE_ROLES)
        response = await _knowledge_bridge(request).query(body, actor)
        return response.model_dump(mode="json")

    @router.get("/{capability:path}")
    def unavailable_query(
        capability: str,
        service: Service,
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> None:
        require_page_size(page_size)
        service.unavailable(capability)

    @router.post("/{capability:path}")
    def unavailable_command(
        capability: str,
        body: CommandRequest,
        service: Service,
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> None:
        del body
        if not idempotency_key.strip() or len(idempotency_key) > 128:
            raise GatewayUnavailable("MANAGEMENT_INVALID_IDEMPOTENCY_KEY", "invalid key", 422)
        service.unavailable(capability)

    return router


def create_layer2_quality_v2_router() -> APIRouter:
    """Return additive V2 routes; composition decides whether to mount them."""
    return layer2_quality_v2_router


def gateway_error_response(request: Request, error: GatewayUnavailable) -> JSONResponse:
    correlation = getattr(request.state, "correlation_id", None) or uuid4()
    return JSONResponse(
        status_code=error.status_code,
        media_type="application/problem+json",
        content={
            "type": f"urn:data-platform:problem:{error.code.lower()}",
            "title": "Management request failed",
            "status": error.status_code,
            "code": error.code,
            "detail": error.detail,
            "correlation_id": str(correlation),
        },
    )
