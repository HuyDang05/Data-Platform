"""Safe FastAPI exception mapping for versioned foundation errors."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import cast
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from data_platform.foundation.application.use_cases.audit import (
    AuditCommand,
    AuditResult,
    RecordAudit,
)
from data_platform.shared.contracts.errors import ErrorEnvelope
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import ErrorDetail, PlatformError, redact_public_text

logger = logging.getLogger(__name__)

_DETAIL_FIELDS = frozenset(
    {
        "field",
        "dependency",
        "task_id",
        "source_id",
        "run_id",
        "status_url",
        "current_revision",
        "expected_revision",
    }
)
_STATUS_BY_CODE = {
    "AUTHENTICATION_REQUIRED": 401,
    "ACCESS_DENIED": 403,
    "NOT_FOUND": 404,
    "ASSET_NOT_FOUND": 404,
    "ASSET_VERSION_NOT_FOUND": 404,
    "PUBLICATION_NOT_ELIGIBLE": 422,
    "CATALOG_MAPPING_UNSUPPORTED": 422,
    "CATALOG_PERMISSION_ERROR": 403,
    "TENANT_SCOPE_VIOLATION": 403,
    "ASSET_BLOCKED": 422,
    "ASSET_STALE": 409,
    "PUBLICATION_VERSION_CONFLICT": 409,
    "CATALOG_PAYLOAD_INVALID": 422,
    "CATALOG_UNAVAILABLE": 503,
    "CONFIG_ERROR": 422,
    "CONFLICT": 409,
    "IDEMPOTENCY_CONFLICT": 409,
    "CLASSIFICATION_INPUT_VERSION_CONFLICT": 409,
    "CLASSIFICATION_CONFLICT": 409,
    "INVALID_REVIEW_ACTION": 422,
    "REVIEW_ALREADY_DECIDED": 409,
    "REVIEW_TASK_NOT_DECIDABLE": 409,
    "REVIEW_VERSION_CONFLICT": 409,
    "REVIEW_ASSIGNMENT_REQUIRED": 403,
    "AUDIT_WRITE_FAILED": 500,
    "REVIEW_TASK_NOT_FOUND": 404,
    "REVIEWER_NOT_ELIGIBLE": 403,
    "REVIEW_SCOPE_DENIED": 403,
    "REASON_REQUIRED": 422,
    "INVALID_CORRECTION": 422,
    "GLOSSARY_TERM_INVALID": 422,
    "OWNER_REFERENCE_INVALID": 422,
    "RETENTION_POLICY_INVALID": 422,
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


def _record_public_error(request: Request, code: str) -> None:
    """Append a bounded audit fact for smoke errors without copying request data."""
    if not request.url.path.startswith("/api/v1/smoke-runs"):
        return
    recorder = cast(RecordAudit | None, getattr(request.app.state, "record_audit", None))
    settings = getattr(request.app.state, "settings", None)
    if recorder is None or settings is None:
        return
    result: AuditResult = (
        "denied" if code in {"AUTHENTICATION_REQUIRED", "ACCESS_DENIED", "NOT_FOUND"} else "failed"
    )
    target = getattr(request.state, "audit_target_id", None)
    try:
        recorder.execute(
            AuditCommand(
                actor_id=getattr(request.state, "audit_actor_id", "anonymous"),
                action=getattr(
                    request.state,
                    "audit_action",
                    "smoke.read" if request.method == "GET" else "smoke.submit",
                ),
                target_type="smoke_run",
                target_id=target if isinstance(target, UUID) else None,
                environment_id=getattr(
                    request.state, "audit_environment_id", settings.environment_id
                ),
                tenant_id=getattr(request.state, "audit_tenant_id", None),
                correlation_id=_correlation_id(request),
                result=result,
                error_code=code,
            )
        )
    except Exception as audit_error:
        logger.error(
            "audit append failed",
            extra={"operation": "audit.append", "error_code": type(audit_error).__name__},
        )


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
        if key in {"task_id", "source_id", "run_id"} and isinstance(value, str):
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


def _error_schema_version(request: Request) -> str:
    if request.url.path.startswith("/api/v7/"):
        return "7.0"
    if request.url.path.startswith("/api/v6/"):
        return "6.0"
    if request.url.path.startswith("/api/v5/"):
        return "5.0"
    if request.url.path.startswith("/api/v4/"):
        return "4.0"
    if request.url.path.startswith("/api/v3/"):
        return "3.0"
    if request.url.path.startswith("/api/v2/"):
        return "2.0"
    return "1.0"


def standard_error_response(
    *,
    code: str,
    message: str,
    retryable: bool,
    status_code: int,
    correlation_id: UUID,
    clock: Clock,
    details: Mapping[str, object] | None = None,
    schema_version: str = "1.0",
) -> JSONResponse:
    """Serialize one exact safe error envelope and matching correlation header."""
    envelope = ErrorEnvelope(
        producer="data-platform-api",
        code=code,
        message=redact_public_text(message),
        retryable=retryable,
        timestamp=clock.now(),
        correlation_id=correlation_id,
        details=_safe_details(details),
    )
    content = envelope.model_dump(mode="json")
    content["schema_version"] = schema_version
    return JSONResponse(
        status_code=status_code,
        content=content,
        headers={"X-Correlation-ID": str(correlation_id)},
    )


async def platform_error_handler(request: Request, error: PlatformError) -> JSONResponse:
    """Map application errors without exposing exception internals."""
    _record_public_error(request, error.code)
    return standard_error_response(
        code=error.code,
        message=error.message,
        retryable=error.retryable,
        status_code=_STATUS_BY_CODE.get(error.code, 400),
        correlation_id=_correlation_id(request),
        clock=_clock(request),
        details=error.details,
        schema_version=_error_schema_version(request),
    )


async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Map framework validation details to one allowlisted field name."""
    errors = error.errors()
    location = tuple(errors[0].get("loc", ())) if errors else ()
    field = ".".join(str(part) for part in location)[:64] if location else "request"
    layer1_source = request.url.path.startswith("/api/v1/sources")
    invalid_scope = (
        request.method == "PUT"
        and request.url.path.endswith("/scope")
        and bool(location)
        and location[0] == "body"
    )
    concealed = layer1_source and bool(location) and location[0] == "path"
    malformed = not layer1_source and (
        "schema_version" in location or (location and location[0] == "path")
    )
    code = (
        "NOT_FOUND"
        if concealed
        else "CONFIG_ERROR"
        if invalid_scope
        else "INVALID_REQUEST"
        if malformed
        else "VALIDATION_ERROR"
    )
    _record_public_error(request, code)
    return standard_error_response(
        code=code,
        message=(
            "Resource not found"
            if concealed
            else "Discovery scope is invalid"
            if invalid_scope
            else "Request is malformed"
            if malformed
            else "Request validation failed"
        ),
        retryable=False,
        status_code=404 if concealed else 400 if malformed else 422,
        correlation_id=_correlation_id(request),
        clock=_clock(request),
        details={"field": field},
        schema_version=_error_schema_version(request),
    )


async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    """Replace framework error bodies with the standard envelope."""
    code = "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR"
    message = "Resource not found" if error.status_code == 404 else "Request failed"
    _record_public_error(request, code)
    return standard_error_response(
        code=code,
        message=message,
        retryable=False,
        status_code=error.status_code,
        correlation_id=_correlation_id(request),
        clock=_clock(request),
        schema_version=_error_schema_version(request),
    )


async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    """Return a fixed internal failure without serializing the exception."""
    _record_public_error(request, "INTERNAL_ERROR")
    logger.exception(
        "unexpected API failure",
        exc_info=error,
        extra={
            "operation": "api.error",
            "error_code": "INTERNAL_ERROR",
            "correlation_id": str(_correlation_id(request)),
        },
    )
    return standard_error_response(
        code="INTERNAL_ERROR",
        message="Internal server error",
        retryable=False,
        status_code=500,
        correlation_id=_correlation_id(request),
        clock=_clock(request),
        schema_version=_error_schema_version(request),
    )
