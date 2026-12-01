"""Layer 1 source, discovery, candidate and manifest routes."""

from __future__ import annotations

from contextlib import suppress
from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query, Request
from fastapi.responses import JSONResponse

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Page,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_runtime import (
    Layer2ManagementFacade,
)

from .dependencies import Service, _actor


def register_sources_routes(router: APIRouter) -> None:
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
