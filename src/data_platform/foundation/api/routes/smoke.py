"""Authorized HTTP adapter for diagnostic smoke submission and status reads."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response

from data_platform.foundation.api.security import require_local_access
from data_platform.foundation.application.use_cases.audit import AuditCommand, RecordAudit
from data_platform.foundation.application.use_cases.smoke import (
    GetSmoke,
    SmokeAccessContext,
    SubmitSmoke,
)
from data_platform.foundation.contracts.smoke import SmokeRunRequest, SmokeRunResponse
from data_platform.shared.contracts.errors import ErrorEnvelope

router = APIRouter(prefix="/api/v1/smoke-runs", tags=["Smoke"])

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


def _record_allowed(request: Request, context: SmokeAccessContext, target_id: UUID) -> None:
    recorder = cast(RecordAudit | None, getattr(request.app.state, "record_audit", None))
    if recorder is None:
        return
    recorder.execute(
        AuditCommand(
            actor_id=context.actor_id,
            action=cast(str, request.state.audit_action),
            target_type="smoke_run",
            target_id=target_id,
            environment_id=context.environment_id,
            tenant_id=context.tenant_id,
            correlation_id=context.correlation_id,
            result="allowed",
        )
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
    context: Annotated[SmokeAccessContext, Depends(require_local_access)] = None,  # type: ignore[assignment]
) -> SmokeRunResponse:
    """Durably accept or recover one scoped idempotent smoke run."""
    del correlation_header  # Middleware owns validation and propagation.
    submit = cast(SubmitSmoke, request.app.state.submit_smoke)
    result = submit.execute(body, idempotency_key=idempotency_key, context=context)
    response.status_code = 202 if result.created else 200
    response.headers["Location"] = f"/api/v1/smoke-runs/{result.run.task_id}"
    request.state.audit_target_id = result.run.task_id
    _record_allowed(request, context, result.run.task_id)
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
    correlation_header: Annotated[
        UUID | None,
        Header(alias="X-Correlation-ID", description="Valid UUID is propagated when supplied."),
    ] = None,
    context: Annotated[SmokeAccessContext, Depends(require_local_access)] = None,  # type: ignore[assignment]
) -> SmokeRunResponse:
    """Return one run only through its complete authenticated scope."""
    del correlation_header  # Middleware owns validation and propagation.
    request.state.audit_target_id = task_id
    get_smoke = cast(GetSmoke, request.app.state.get_smoke)
    result = get_smoke.execute(task_id, context=context)
    _record_allowed(request, context, task_id)
    return result
