"""L2-M06 semantic enrichment routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

from .dependencies import Layer2Service, _actor


def register_semantic_routes(router: APIRouter) -> None:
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
