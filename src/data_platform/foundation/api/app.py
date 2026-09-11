"""FastAPI process shell for foundation-owned HTTP adapters."""

from __future__ import annotations

from typing import Any, cast

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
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
from data_platform.foundation.application.use_cases.audit import RecordAudit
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
    record_audit: RecordAudit | None = None,
    settings: EnvironmentConfiguration | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    """Create the foundation API with shared middleware and error contracts."""
    runtime_clock = clock or SystemClock()
    app = FastAPI(
        title="Data Platform Foundation API",
        version="0.1.0",
        description=(
            "Contract version 1.0 for F000 health and diagnostic smoke operations. "
            "This API contains no Layer 1 source, discovery, metadata or catalog endpoints."
        ),
        license_info={
            "name": "Internal academic project",
            "identifier": "LicenseRef-Internal-Academic-Project",
        },
        servers=[{"url": "http://127.0.0.1:8000", "description": "Local development only"}],
        openapi_tags=[
            {
                "name": "Health",
                "description": "Local readiness observations with sanitized dependency status.",
            },
            {"name": "Smoke", "description": "Authorized diagnostic background execution."},
        ],
        docs_url="/docs",
        openapi_url="/openapi.json",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.clock = runtime_clock
    app.state.health_use_case = health_use_case
    app.state.submit_smoke = submit_smoke
    app.state.get_smoke = get_smoke
    app.state.record_audit = record_audit
    app.state.settings = settings
    app.add_middleware(CorrelationIdMiddleware, clock=runtime_clock)
    app.add_exception_handler(PlatformError, platform_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(health_router)
    app.include_router(smoke_router)

    def public_openapi() -> dict[str, Any]:
        """Generate the runtime contract and remove FastAPI's unused 422 for path parsing."""
        if app.openapi_schema is None:
            schema = get_openapi(
                title=app.title,
                version=app.version,
                openapi_version=app.openapi_version,
                description=app.description,
                routes=app.routes,
                tags=app.openapi_tags,
                servers=app.servers,
                license_info=app.license_info,
            )
            get_operation = schema["paths"]["/api/v1/smoke-runs/{task_id}"]["get"]
            cast(dict[str, object], get_operation["responses"]).pop("422", None)
            for path in ("/api/v1/smoke-runs", "/api/v1/smoke-runs/{task_id}"):
                all_paths = cast(dict[str, Any], schema["paths"])
                path_item = cast(dict[str, Any], all_paths[path])
                for operation in path_item.values():
                    parameters = cast(list[dict[str, object]], operation.get("parameters", []))
                    for parameter in parameters:
                        if parameter.get("name") in {"X-Environment-ID", "X-Tenant-ID"}:
                            parameter["required"] = True
                            parameter_schema = cast(dict[str, Any], parameter["schema"])
                            variants = cast(list[dict[str, Any]], parameter_schema.pop("anyOf", []))
                            concrete = next(
                                (variant for variant in variants if variant.get("type") != "null"),
                                {},
                            )
                            title = parameter_schema.get("title")
                            parameter_schema.update(concrete)
                            if title is not None:
                                parameter_schema["title"] = title
            health_operation = schema["paths"]["/health"]["get"]
            cast(dict[str, object], health_operation["responses"]).pop("422", None)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = public_openapi  # type: ignore[method-assign]
    return app
