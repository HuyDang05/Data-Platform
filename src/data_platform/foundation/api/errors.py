"""Safe FastAPI exception mapping for versioned foundation errors."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from data_platform.shared.contracts.errors import ErrorEnvelope
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import ErrorDetail, PlatformError

_DETAIL_FIELDS = frozenset(
    {"field", "dependency", "task_id", "status_url", "current_revision", "expected_revision"}
)
_STATUS_BY_CODE = {
    "AUTHENTICATION_REQUIRED": 401,
    "ACCESS_DENIED": 403,
    "NOT_FOUND": 404,
    "IDEMPOTENCY_CONFLICT": 409,
    "DEPENDENCY_UNAVAILABLE": 503,
    "PUBLISH_UNCONFIRMED": 503,
}
_DEPENDENCIES = frozenset({"operational_database", "migration", "broker", "worker"})


def _correlation_id(request: Request) -> UUID:
    value = getattr(request.state, "correlation_id", None)
    return value if isinstance(value, UUID) else uuid4()


def _clock(request: Request) -> Clock:
    value = getattr(request.app.state, "clock", None)
    return cast(Clock, value) if value is not None else SystemClock()


def _safe_details(details: Mapping[str, object] | None) -> dict[str, ErrorDetail] | None:
    if not details:
        return None
    safe: dict[str, ErrorDetail] = {}
    for key, value in details.items():
        if key not in _DETAIL_FIELDS:
            continue
        if key == "dependency" and value in _DEPENDENCIES:
            safe[key] = value
            continue
        if key == "field" and isinstance(value, str) and 0 < len(value) <= 64:
            safe[key] = value
            continue
        if key in {"current_revision", "expected_revision"} and (
            value is None or (isinstance(value, str) and len(value) <= 64)
        ):
            safe[key] = value
            continue
        if key == "task_id" and isinstance(value, str):
            try:
                safe[key] = str(UUID(value))
            except ValueError:
                continue
            continue
        if (
            key == "status_url"
            and isinstance(value, str)
            and value.startswith("/api/v1/smoke-runs/")
            and len(value) <= 128
        ):
            safe[key] = value
    return safe or None


def standard_error_response(
    *,
    code: str,
    message: str,
    retryable: bool,
    status_code: int,
    correlation_id: UUID,
    clock: Clock,
    details: Mapping[str, object] | None = None,
) -> JSONResponse:
    """Serialize one exact safe error envelope and matching correlation header."""
    envelope = ErrorEnvelope(
        producer="data-platform-api",
        code=code,
        message=message,
        retryable=retryable,
        timestamp=clock.now(),
        correlation_id=correlation_id,
        details=_safe_details(details),
    )
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
        headers={"X-Correlation-ID": str(correlation_id)},
    )


async def platform_error_handler(request: Request, error: PlatformError) -> JSONResponse:
    """Map application errors without exposing exception internals."""
    return standard_error_response(
        code=error.code,
        message=error.message,
        retryable=error.retryable,
        status_code=_STATUS_BY_CODE.get(error.code, 400),
        correlation_id=_correlation_id(request),
        clock=_clock(request),
        details=error.details,
    )


async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Map framework validation details to one allowlisted field name."""
    errors = error.errors()
    field = ".".join(str(part) for part in errors[0].get("loc", ()))[:64] if errors else "request"
    return standard_error_response(
        code="VALIDATION_ERROR",
        message="Request validation failed",
        retryable=False,
        status_code=422,
        correlation_id=_correlation_id(request),
        clock=_clock(request),
        details={"field": field},
    )


async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    """Replace framework error bodies with the standard envelope."""
    code = "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR"
    message = "Resource not found" if error.status_code == 404 else "Request failed"
    return standard_error_response(
        code=code,
        message=message,
        retryable=False,
        status_code=error.status_code,
        correlation_id=_correlation_id(request),
        clock=_clock(request),
    )


async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    """Return a fixed internal failure without serializing the exception."""
    del error
    return standard_error_response(
        code="INTERNAL_ERROR",
        message="Internal server error",
        retryable=False,
        status_code=500,
        correlation_id=_correlation_id(request),
        clock=_clock(request),
    )
