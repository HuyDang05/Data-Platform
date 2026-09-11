"""FastAPI process shell for foundation-owned HTTP adapters."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.types import Lifespan

from data_platform.foundation.api.errors import (
    http_error_handler,
    platform_error_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from data_platform.foundation.api.middleware import CorrelationIdMiddleware
from data_platform.foundation.api.routes.health import router as health_router
from data_platform.foundation.api.routes.smoke import router as smoke_router
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.application.use_cases.smoke import GetSmoke, SubmitSmoke
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import PlatformError


def create_app(
    *,
    lifespan: Lifespan[FastAPI] | None = None,
    health_use_case: GetHealth | None = None,
    submit_smoke: SubmitSmoke | None = None,
    get_smoke: GetSmoke | None = None,
    settings: EnvironmentConfiguration | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    """Create the foundation API with shared middleware and error contracts."""
    runtime_clock = clock or SystemClock()
    app = FastAPI(
        title="KLTN Data Platform",
        version="0.1.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.clock = runtime_clock
    app.state.health_use_case = health_use_case
    app.state.submit_smoke = submit_smoke
    app.state.get_smoke = get_smoke
    app.state.settings = settings
    app.add_middleware(CorrelationIdMiddleware, clock=runtime_clock)
    app.add_exception_handler(PlatformError, platform_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(health_router)
    app.include_router(smoke_router)
    return app
