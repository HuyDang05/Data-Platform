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
from data_platform.foundation.api.security import LocalAccessConfiguration
from data_platform.foundation.application.use_cases.audit import RecordAudit
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.application.use_cases.smoke import GetSmoke, SubmitSmoke
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import PlatformError

_HEALTH_EXAMPLE: dict[str, Any] = {
    "schema_version": "1.0",
    "producer": "data-platform-api",
    "status": "healthy",
    "application": {
        "name": "data-platform",
        "version": "0.1.0",
        "source_revision": "a" * 40,
        "supported_migration_heads": ["f000_0001"],
    },
    "observed_at": "2026-09-10T09:00:00Z",
    "correlation_id": "1abcc6f0-3adc-4f66-9ffd-dedc36463af7",
    "checks": {
        "operational_database": {"status": "up", "duration_ms": 3, "error_code": None},
        "migration": {"status": "compatible", "duration_ms": 4, "error_code": None},
        "broker": {"status": "up", "duration_ms": 2, "error_code": None},
    },
    "scope": {"worker_execution_checked": False, "crm_provisioning_checked": False},
}
_SMOKE_REQUEST_EXAMPLE: dict[str, Any] = {
    "schema_version": "1.0",
    "producer": "developer-cli",
    "payload": {"probe": "ping", "nonce": "2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1"},
}
_SMOKE_RESPONSE_EXAMPLE: dict[str, Any] = {
    "schema_version": "1.0",
    "producer": "data-platform-api",
    "task_id": "11111111-1111-4111-8111-111111111111",
    "state": "succeeded",
    "dispatch_state": "published",
    "idempotency_key": "quickstart-00000001",
    "input_sha256": "b" * 64,
    "correlation_id": "22222222-2222-4222-8222-222222222222",
    "environment_id": "f000-development-dev",
    "tenant_id": "tenant-dev",
    "execution_attempt_count": 1,
    "dispatch_attempt_count": 1,
    "deadline_at": "2026-09-10T09:01:00Z",
    "created_at": "2026-09-10T09:00:00Z",
    "updated_at": "2026-09-10T09:00:01Z",
    "completed_at": "2026-09-10T09:00:01Z",
    "build": {
        "name": "data-platform",
        "version": "0.1.0",
        "source_revision": "a" * 40,
        "supported_migration_heads": ["f000_0001"],
    },
    "result": {"probe": "pong", "input_sha256": "b" * 64},
    "error": None,
}


def create_app(
    *,
    lifespan: Lifespan[FastAPI] | None = None,
    health_use_case: GetHealth | None = None,
    submit_smoke: SubmitSmoke | None = None,
    get_smoke: GetSmoke | None = None,
    record_audit: RecordAudit | None = None,
    settings: LocalAccessConfiguration | None = None,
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
            all_paths = cast(dict[str, Any], schema["paths"])
            get_operation = all_paths["/api/v1/smoke-runs/{task_id}"]["get"]
            cast(dict[str, object], get_operation["responses"]).pop("422", None)
            for path in (path for path in all_paths if path.startswith("/api/v1/")):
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
            for path in ("/api/v1/sources", "/api/v1/sources/{source_id}"):
                if path in all_paths and "get" in all_paths[path]:
                    responses = cast(dict[str, object], all_paths[path]["get"]["responses"])
                    responses.pop("422", None)
            connection_path = "/api/v1/sources/{source_id}/connection-tests"
            if connection_path in all_paths:
                responses = cast(dict[str, object], all_paths[connection_path]["post"]["responses"])
                responses.pop("422", None)
            discovery_path = "/api/v1/sources/{source_id}/discoveries"
            if discovery_path in all_paths:
                responses = cast(dict[str, object], all_paths[discovery_path]["post"]["responses"])
                responses.pop("422", None)
            operation_path = "/api/v1/operation-runs/{run_id}"
            if operation_path in all_paths:
                responses = cast(dict[str, object], all_paths[operation_path]["get"]["responses"])
                responses.pop("422", None)
            for asset_path in (
                "/api/v1/assets",
                "/api/v1/assets/{asset_id}",
                "/api/v1/assets/{asset_id}/versions",
            ):
                if asset_path in all_paths:
                    responses = cast(dict[str, object], all_paths[asset_path]["get"]["responses"])
                    responses.pop("422", None)
            health_operation = schema["paths"]["/health"]["get"]
            cast(dict[str, object], health_operation["responses"]).pop("422", None)
            components = cast(dict[str, Any], schema["components"])["schemas"]
            cast(dict[str, Any], components["HealthObservation"])["examples"] = [_HEALTH_EXAMPLE]
            cast(dict[str, Any], components["SmokeRunRequest"])["examples"] = [
                _SMOKE_REQUEST_EXAMPLE
            ]
            cast(dict[str, Any], components["SmokeRunResponse"])["examples"] = [
                _SMOKE_RESPONSE_EXAMPLE
            ]
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = public_openapi  # type: ignore[method-assign]
    return app
