"""L5-M01 browser-only management routes."""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

from .access import register_access_routes
from .chunking import register_chunking_routes
from .dependencies import (
    _KNOWLEDGE_ROLES,
    _LAYER3_READ_ROLES,
    Layer2Service,
    Layer3Service,
    Service,
    _actor,
    _knowledge_bridge,
    _layer2_service,
    _layer3_service,
    _optional_layer2_events,
    _service,
)
from .entity_resolution import (
    register_entity_resolution_routes,
    register_entity_resolution_routes_2,
)
from .governance import register_governance_routes
from .normalization import register_normalization_routes
from .platform import register_platform_routes
from .quality import register_quality_routes
from .runs import register_runs_routes
from .semantic import register_semantic_routes
from .sources import register_sources_routes


def create_management_router() -> APIRouter:
    router = APIRouter(prefix="/api/management/v1", tags=["Management Gateway"])
    register_access_routes(router)
    register_platform_routes(router)
    register_normalization_routes(router)
    register_entity_resolution_routes(router)
    register_semantic_routes(router)
    register_chunking_routes(router)
    register_quality_routes(router)
    register_entity_resolution_routes_2(router)
    register_runs_routes(router)
    register_sources_routes(router)
    register_governance_routes(router)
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


__all__ = [
    "_KNOWLEDGE_ROLES",
    "_LAYER3_READ_ROLES",
    "Layer2Service",
    "Layer3Service",
    "Service",
    "_actor",
    "_knowledge_bridge",
    "_layer2_service",
    "_layer3_service",
    "_optional_layer2_events",
    "_service",
    "create_management_router",
    "gateway_error_response",
]
