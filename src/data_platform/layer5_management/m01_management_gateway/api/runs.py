"""Processing run and entity routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Page,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.normalized_output_preview import (
    PREVIEW_MAX_PAGE_SIZE,
)

from .dependencies import Layer2Service, _actor


def register_runs_routes(router: APIRouter) -> None:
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
