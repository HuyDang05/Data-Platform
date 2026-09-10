"""Public localhost health route."""

from __future__ import annotations

from typing import cast
from uuid import UUID

from fastapi import APIRouter, Request, Response

from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.contracts.health import HealthObservation
from data_platform.shared.contracts.errors import ErrorEnvelope
from data_platform.shared.kernel.errors import PlatformError

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    operation_id="getHealth",
    response_model=HealthObservation,
    responses={
        400: {"model": ErrorEnvelope, "description": "Invalid correlation context."},
        503: {"model": HealthObservation, "description": "A scoped dependency is unavailable."},
    },
    openapi_extra={"security": []},
    summary="Observe API, operational database, migration and broker readiness",
)
def get_health(request: Request, response: Response) -> HealthObservation:
    """Return one bounded observation with 200/503 readiness semantics."""
    health_use_case = getattr(request.app.state, "health_use_case", None)
    if health_use_case is None:
        raise PlatformError(
            code="DEPENDENCY_UNAVAILABLE",
            message="Health service is unavailable",
            retryable=True,
        )
    correlation_id = cast(UUID, request.state.correlation_id)
    observation = cast(GetHealth, health_use_case).execute(correlation_id)
    response.status_code = 200 if observation.status == "healthy" else 503
    response.headers["X-Correlation-ID"] = str(correlation_id)
    return observation
