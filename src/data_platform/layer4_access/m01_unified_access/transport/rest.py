"""Thin REST adapter for unified governed knowledge access."""

from __future__ import annotations

from typing import cast
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse

from data_platform.foundation.api.errors import error_envelope_response

from ..application.mapping import map_error
from ..composition import UnifiedAccessRuntime
from ..domain.errors import DependencyUnavailable, UnifiedAccessError
from ..public.v1 import (
    GovernedKnowledgeResponseV1,
    KnowledgeCapabilitySnapshotV1,
    KnowledgeQueryV1,
)

router = APIRouter(prefix="/api/knowledge/v1", tags=["Knowledge"])
_STATUS_BY_CODE = {
    "L4_AUTH_REQUIRED": 401,
    "L4_ACCESS_DENIED": 403,
    "L4_INVALID_REQUEST": 400,
    "L4_BUDGET_EXCEEDED": 422,
    "L4_RATE_LIMITED": 429,
    "L4_SNAPSHOT_UNAVAILABLE": 503,
    "L4_AUDIT_UNAVAILABLE": 503,
    "L4_DEADLINE_EXCEEDED": 504,
    "L4_STORE_UNAVAILABLE": 503,
    "L4_INTERNAL_ERROR": 500,
}


def _runtime(request: Request) -> UnifiedAccessRuntime:
    value = getattr(request.app.state, "unified_access", None)
    if not isinstance(value, UnifiedAccessRuntime):
        raise DependencyUnavailable("M01 runtime is unavailable")
    return value


def _require_principal(request: Request) -> None:
    if getattr(request.state, "verified_principal", None) is None:
        raise HTTPException(status_code=401, detail="verified principal required")


@router.get("/capabilities", response_model=KnowledgeCapabilitySnapshotV1)
def read_capabilities(request: Request) -> KnowledgeCapabilitySnapshotV1:
    _require_principal(request)
    runtime = _runtime(request)
    clock = cast(object, getattr(request.app.state, "clock", None))
    if clock is None or not hasattr(clock, "now"):
        raise DependencyUnavailable("runtime clock is unavailable")
    return runtime.capabilities.execute(clock.now())


@router.post("/query", response_model=GovernedKnowledgeResponseV1)
async def execute_query(
    body: KnowledgeQueryV1,
    request: Request,
) -> GovernedKnowledgeResponseV1:
    _require_principal(request)
    runtime = _runtime(request)
    if runtime.execute is None:
        raise DependencyUnavailable("business query ingress is disabled")
    return await runtime.execute.execute(body, request)


def create_unified_access_router() -> APIRouter:
    return router


async def unified_access_error_handler(request: Request, error: UnifiedAccessError) -> JSONResponse:
    clock = getattr(request.app.state, "clock", None)
    correlation = getattr(request.state, "correlation_id", None)
    if clock is None or not hasattr(clock, "now"):
        raise RuntimeError("runtime clock is unavailable")
    correlation_id = correlation if isinstance(correlation, UUID) else uuid4()
    value = map_error(error, correlation_id=correlation_id, now=clock.now())
    return error_envelope_response(
        envelope=value,
        status_code=_STATUS_BY_CODE.get(value.code, 500),
    )


__all__ = ["create_unified_access_router", "unified_access_error_handler"]
