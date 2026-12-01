"""L2-M07 chunking and embedding routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

from .dependencies import Layer2Service, _actor


def register_chunking_routes(router: APIRouter) -> None:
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
