"""Safe M01 Problem Details mapping."""

from __future__ import annotations

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from data_platform.layer1_integration.contracts.v1.problems import (
    ProblemDetailsV1,
    SourceRegistryErrorCode,
    ViolationV1,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError


async def source_registry_error_handler(
    request: Request, error: SourceRegistryError
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    correlation_id = getattr(request.state, "correlation_id", None)
    if request_id is None or correlation_id is None:
        from uuid import uuid4

        request_id = request_id or uuid4()
        correlation_id = correlation_id or uuid4()
    try:
        code = SourceRegistryErrorCode(error.code)
    except ValueError:
        code = SourceRegistryErrorCode.FORBIDDEN
    problem = ProblemDetailsV1(
        type=f"urn:data-platform:error:{code.value.lower()}",
        title=code.value.replace("L1-", "").replace("-", " ").title(),
        status=error.status,
        detail=error.detail,
        error_code=code,
        retryable=error.retryable,
        request_id=request_id,
        correlation_id=correlation_id,
        current_etag=error.current_etag,
        failed_gates=list(error.failed_gates),
    )
    return JSONResponse(
        status_code=error.status,
        content=problem.model_dump(mode="json"),
        media_type="application/problem+json",
    )


async def request_validation_error_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """Return validation evidence without echoing potentially secret request values."""
    from uuid import uuid4

    request_id = getattr(request.state, "request_id", None) or uuid4()
    correlation_id = getattr(request.state, "correlation_id", None) or uuid4()
    violations = []
    sensitive = False
    for item in error.errors():
        location = ".".join(str(part) for part in item.get("loc", ()) if part != "body")
        sensitive = sensitive or any(
            token in location.lower()
            for token in ("password", "secret", "token", "authorization", "private_key")
        )
        violations.append(
            ViolationV1(
                field_path=location or "request",
                rule_id=str(item.get("type", "invalid_request"))[:64],
                rejected_value="[REDACTED]",
            )
        )
    code = (
        SourceRegistryErrorCode.SECRET_IN_CONFIG if sensitive else SourceRegistryErrorCode.FORBIDDEN
    )
    problem = ProblemDetailsV1(
        type=f"urn:data-platform:error:{code.value.lower()}",
        title="Invalid Request",
        status=422,
        detail="request validation failed",
        error_code=code,
        retryable=False,
        request_id=request_id,
        correlation_id=correlation_id,
        violations=violations,
    )
    return JSONResponse(
        status_code=422,
        content=problem.model_dump(mode="json"),
        media_type="application/problem+json",
    )
