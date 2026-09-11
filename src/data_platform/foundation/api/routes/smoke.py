"""Authorized HTTP adapter for diagnostic smoke submission and status reads."""

from __future__ import annotations

import hmac
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Header, Request, Response, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from data_platform.foundation.application.use_cases.smoke import (
    GetSmoke,
    SmokeAccessContext,
    SubmitSmoke,
)
from data_platform.foundation.contracts.smoke import SmokeRunRequest, SmokeRunResponse
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.shared.contracts.errors import ErrorEnvelope
from data_platform.shared.kernel.errors import PlatformError

router = APIRouter(prefix="/api/v1/smoke-runs", tags=["Smoke"])
_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="LocalBearer",
    bearerFormat="opaque-local-token",
    description="Runtime-generated development token loaded from a secret file.",
)

_CORRELATION_RESPONSE_HEADER = {
    "description": "Correlation ID used by response, logs, audit and worker.",
    "schema": {"type": "string", "format": "uuid"},
}
_LOCATION_RESPONSE_HEADER = {
    "description": "Relative status URL for the logical run.",
    "schema": {
        "type": "string",
        "pattern": r"^/api/v1/smoke-runs/[0-9a-f-]{36}$",
    },
}


def _context(
    request: Request,
    authorization: HTTPAuthorizationCredentials | None,
    environment_id: str,
    tenant_id: str,
) -> SmokeAccessContext:
    settings = cast(EnvironmentConfiguration, request.app.state.settings)
    if authorization is None or authorization.scheme.lower() != "bearer":
        raise PlatformError(
            code="AUTHENTICATION_REQUIRED",
            message="A valid local bearer token is required",
            retryable=False,
        )
    supplied = authorization.credentials
    expected = settings.development_token().get_secret_value()
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise PlatformError(
            code="AUTHENTICATION_REQUIRED",
            message="A valid local bearer token is required",
            retryable=False,
        )
    if environment_id != settings.environment_id or tenant_id != settings.tenant_id:
        raise PlatformError(
            code="ACCESS_DENIED",
            message="Request context is outside the local environment",
            retryable=False,
        )
    return SmokeAccessContext(
        environment_id=environment_id,
        tenant_id=tenant_id,
        actor_id="local-developer",
        correlation_id=cast(UUID, request.state.correlation_id),
    )


_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status: {
        "model": ErrorEnvelope,
        "headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER},
    }
    for status in (400, 401, 403, 409, 422, 503)
}


@router.post(
    "",
    operation_id="submitSmokeRun",
    response_model=SmokeRunResponse,
    status_code=202,
    responses={
        200: {
            "model": SmokeRunResponse,
            "headers": {
                "X-Correlation-ID": _CORRELATION_RESPONSE_HEADER,
                "Location": _LOCATION_RESPONSE_HEADER,
            },
        },
        202: {
            "headers": {
                "X-Correlation-ID": _CORRELATION_RESPONSE_HEADER,
                "Location": _LOCATION_RESPONSE_HEADER,
            }
        },
        **_ERROR_RESPONSES,
        503: {
            "model": ErrorEnvelope,
            "headers": {
                "X-Correlation-ID": _CORRELATION_RESPONSE_HEADER,
                "Retry-After": {
                    "description": "Minimum delay before checking durable status again.",
                    "schema": {"type": "integer", "minimum": 1},
                },
            },
        },
    },
)
def submit_smoke_run(
    body: SmokeRunRequest,
    request: Request,
    response: Response,
    environment_id: Annotated[
        str,
        Header(
            alias="X-Environment-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ],
    tenant_id: Annotated[
        str,
        Header(
            alias="X-Tenant-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ],
    idempotency_key: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=8,
            max_length=128,
            pattern=r"^[A-Za-z0-9._:-]+$",
        ),
    ],
    correlation_header: Annotated[
        UUID | None,
        Header(alias="X-Correlation-ID", description="Valid UUID is propagated when supplied."),
    ] = None,
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(_bearer)] = None,
) -> SmokeRunResponse:
    """Durably accept or recover one scoped idempotent smoke run."""
    del correlation_header  # Middleware owns validation and propagation.
    context = _context(request, authorization, environment_id, tenant_id)
    submit = cast(SubmitSmoke, request.app.state.submit_smoke)
    result = submit.execute(body, idempotency_key=idempotency_key, context=context)
    response.status_code = 202 if result.created else 200
    response.headers["Location"] = f"/api/v1/smoke-runs/{result.run.task_id}"
    return result.run


@router.get(
    "/{task_id}",
    operation_id="getSmokeRun",
    response_model=SmokeRunResponse,
    responses={
        200: {"headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER}},
        400: {
            "model": ErrorEnvelope,
            "headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER},
        },
        401: {
            "model": ErrorEnvelope,
            "headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER},
        },
        403: {
            "model": ErrorEnvelope,
            "headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER},
        },
        404: {
            "model": ErrorEnvelope,
            "headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER},
        },
        503: {
            "model": ErrorEnvelope,
            "headers": {"X-Correlation-ID": _CORRELATION_RESPONSE_HEADER},
        },
    },
)
def get_smoke_run(
    task_id: UUID,
    request: Request,
    environment_id: Annotated[
        str,
        Header(
            alias="X-Environment-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ],
    tenant_id: Annotated[
        str,
        Header(
            alias="X-Tenant-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ],
    correlation_header: Annotated[
        UUID | None,
        Header(alias="X-Correlation-ID", description="Valid UUID is propagated when supplied."),
    ] = None,
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(_bearer)] = None,
) -> SmokeRunResponse:
    """Return one run only through its complete authenticated scope."""
    del correlation_header  # Middleware owns validation and propagation.
    context = _context(request, authorization, environment_id, tenant_id)
    get_smoke = cast(GetSmoke, request.app.state.get_smoke)
    return get_smoke.execute(task_id, context=context)
