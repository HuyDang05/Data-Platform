"""L5-M01 browser-only management routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import JSONResponse

from .application import GatewayService, GatewayUnavailable
from .contracts import CommandRequest, Page
from .domain import require_page_size


def _service(request: Request) -> GatewayService:
    service = getattr(request.app.state, "management_gateway", None)
    if not isinstance(service, GatewayService):
        raise GatewayUnavailable("MANAGEMENT_NOT_COMPOSED", "management gateway is unavailable")
    return service


Service = Annotated[GatewayService, Depends(_service)]


def create_management_router() -> APIRouter:
    router = APIRouter(prefix="/api/management/v1", tags=["Management Gateway"])

    @router.get("/dashboard")
    def dashboard(service: Service) -> dict[str, Any]:
        return service.dashboard()

    @router.get("/connectors", response_model=Page)
    def connectors(service: Service) -> Page:
        return Page(items=service.connectors())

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
    ) -> Page:
        items, cursor = service.sources(
            organization_id,
            principal_id,
            frozenset(item.strip() for item in roles.split(",") if item.strip()),
            page_size,
        )
        return Page(items=items, next_cursor=cursor)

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
