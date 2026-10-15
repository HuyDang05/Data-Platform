"""Small same-origin API used by the Demo-0 through Demo-5 management console."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import psycopg
from fastapi import FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.source_registry.api.errors import source_registry_error_handler
from data_platform.layer1.source_registry.application.commands._support import projection_body
from data_platform.layer1.source_registry.application.commands.create_config_version import (
    CreateConfigVersionInput,
)
from data_platform.layer1.source_registry.application.commands.update_source import (
    UpdateSourceInput,
)
from data_platform.layer1.source_registry.application.models import (
    AccessContext,
    CommandMetadata,
    ConfigurationInput,
    RegisterSourceInput,
)
from data_platform.layer1.source_registry.application.projections import SourceFilter
from data_platform.layer1.source_registry.composition import SourceRegistryContainer
from data_platform.layer1.source_registry.domain.endpoints import PostgreSQLEndpoint
from data_platform.layer1.source_registry.domain.enums import SourceType, TlsMode
from data_platform.layer1.source_registry.domain.errors import SourceRegistryError
from data_platform.layer1.source_registry.domain.identifiers import DisplayName, OwnerId, SourceKey
from data_platform.layer1.source_registry.domain.scopes import PostgreSQLScope
from data_platform.layer1.validation_discovery.api.router import router as m03_router
from data_platform.layer1.validation_discovery.infrastructure.synchronous_workflow import (
    M03WorkflowError,
    SynchronousPostgreSQLWorkflow,
)


class CreatePostgreSQLSourceRequest(BaseModel):
    """Secret-free source registration input for the configured demo database."""

    model_config = ConfigDict(extra="forbid")

    source_key: str = Field(pattern=r"^[a-z][a-z0-9-]{2,63}$")
    display_name: str = Field(min_length=3, max_length=120)
    include_schemas: list[str] = Field(min_length=1, max_length=20)


class ManagementConsoleService(Protocol):
    def connection_profile(self) -> dict[str, object]: ...

    def list_sources(self) -> list[dict[str, Any]]: ...

    def create_source(
        self, payload: CreatePostgreSQLSourceRequest, *, idempotency_key: str
    ) -> dict[str, Any]: ...

    def validate_source(self, source_id: UUID) -> dict[str, object]: ...

    def discover_source(self, source_id: UUID) -> dict[str, object]: ...

    def publication_status(self, source_id: UUID) -> dict[str, object]: ...

    def publish_source(self, source_id: UUID, *, idempotency_key: str) -> dict[str, object]: ...


class HealthService(Protocol):
    def execute(self, correlation_id: UUID) -> object: ...


class DemoManagementService:
    """Synchronous demo orchestration over real M01 persistence and PostgreSQL metadata I/O."""

    def __init__(
        self,
        source_registry: SourceRegistryContainer,
        settings: EnvironmentConfiguration,
        workflow: SynchronousPostgreSQLWorkflow,
    ) -> None:
        self._source_registry = source_registry
        self._settings = settings
        self._workflow = workflow
        self._credential_ref_id = uuid5(
            NAMESPACE_URL, f"data-platform:{settings.tenant_id}:operational-postgresql"
        )

    @property
    def credential_ref_id(self) -> UUID:
        return self._credential_ref_id

    def _context(self) -> AccessContext:
        request_id = uuid4()
        return AccessContext(
            organization_id=self._settings.tenant_id,
            principal_id="demo-operator",
            roles=frozenset({"PLATFORM_ADMIN"}),
            request_id=request_id,
            correlation_id=request_id,
        )

    def connection_profile(self) -> dict[str, object]:
        identity = self._settings.operational_identity
        return {
            "host": identity.host,
            "port": identity.port,
            "database": identity.database,
            "tls_mode": "VERIFY_FULL",
        }

    def list_sources(self) -> list[dict[str, Any]]:
        context = self._context()
        page = self._source_registry.list_sources.execute(
            SourceFilter(
                organization_id=context.organization_id,
                source_type=SourceType.POSTGRESQL,
                page_size=200,
            ),
            context,
        )
        return [projection_body(item) for item in page.items]

    def create_source(
        self, payload: CreatePostgreSQLSourceRequest, *, idempotency_key: str
    ) -> dict[str, Any]:
        context = self._context()
        identity = self._settings.operational_identity
        result = self._source_registry.register_source.execute(
            RegisterSourceInput(
                source_key=SourceKey.parse(payload.source_key),
                display_name=DisplayName.parse(payload.display_name),
                configuration=ConfigurationInput(
                    source_type=SourceType.POSTGRESQL,
                    endpoint=PostgreSQLEndpoint(
                        host=identity.host,
                        port=identity.port,
                        database=identity.database,
                        tls_mode=TlsMode.REQUIRE,
                    ),
                    scope=PostgreSQLScope(
                        include_schemas=tuple(payload.include_schemas),
                        include_relations=(),
                        exclude_relations=(),
                    ),
                    credential_ref_id=self._credential_ref_id,
                ),
                technical_owner_id=OwnerId("demo-platform-team"),
                business_owner_id=OwnerId("demo-data-owner"),
            ),
            CommandMetadata(
                context=context,
                idempotency_key=idempotency_key,
                occurred_at=self._source_registry.clock.now(),
            ),
        )
        return result.body

    def prepare_demo_source(self) -> dict[str, Any]:
        """Ensure the repeatable demo source exists and has the minimum publish ownership."""
        existing = next(
            (source for source in self.list_sources() if source["source_key"] == "supabase-demo"),
            None,
        )
        if existing is None:
            return self.create_source(
                CreatePostgreSQLSourceRequest(
                    source_key="supabase-demo",
                    display_name="Supabase Demo",
                    include_schemas=["public"],
                ),
                idempotency_key="prepare-supabase-demo-v1",
            )
        source_id = UUID(str(existing["source_id"]))
        context = self._context()
        projection = self._source_registry.get_source.execute(source_id, context)
        if existing.get("business_owner_id") is None:
            result = self._source_registry.update_source.execute(
                UpdateSourceInput(
                    source_id=source_id,
                    display_name=None,
                    technical_owner_id=None,
                    business_owner_id=OwnerId("demo-data-owner"),
                    change_business_owner=True,
                ),
                CommandMetadata(
                    context=context,
                    idempotency_key="prepare-demo-business-owner-v1",
                    occurred_at=self._source_registry.clock.now(),
                    if_match=projection.etag,
                ),
            )
            projection = self._source_registry.get_source.execute(source_id, context)
            existing = result.body
        history = self._source_registry.get_config_history.execute(source_id, context)
        latest = dict(history[-1])
        endpoint = cast(dict[str, object], latest["endpoint"])
        if endpoint.get("tls_mode") != TlsMode.REQUIRE.value:
            identity = self._settings.operational_identity
            scope = cast(dict[str, object], latest["scope"])
            configured_schemas = cast(
                list[object] | tuple[object, ...], scope.get("include_schemas", ["public"])
            )
            self._source_registry.create_config_version.execute(
                CreateConfigVersionInput(
                    source_id=source_id,
                    configuration=ConfigurationInput(
                        source_type=SourceType.POSTGRESQL,
                        endpoint=PostgreSQLEndpoint(
                            host=identity.host,
                            port=identity.port,
                            database=identity.database,
                            tls_mode=TlsMode.REQUIRE,
                        ),
                        scope=PostgreSQLScope(
                            include_schemas=tuple(str(item) for item in configured_schemas),
                            include_relations=(),
                            exclude_relations=(),
                        ),
                        credential_ref_id=self._credential_ref_id,
                    ),
                    change_summary="Use TLS-required mode supported by the Supabase pooler",
                ),
                CommandMetadata(
                    context=context,
                    idempotency_key="prepare-supabase-tls-require-v1",
                    occurred_at=self._source_registry.clock.now(),
                    if_match=projection.etag,
                ),
            )
        return existing

    def validate_source(self, source_id: UUID) -> dict[str, object]:
        configuration = self._configuration(source_id)
        config_id = UUID(str(configuration["config_version_id"]))
        run_id = self._workflow.request_validation(source_id, config_id, str(uuid4()))
        result = self._workflow.get_validation(run_id)
        endpoint = cast(dict[str, object], configuration["endpoint"])
        return {
            "run_id": str(run_id),
            "status": "AVAILABLE" if result["status"] == "SUCCEEDED" else "UNAVAILABLE",
            "database": endpoint["database"],
            "error_code": result.get("error_code"),
            "steps": result["steps"],
        }

    def discover_source(self, source_id: UUID) -> dict[str, object]:
        configuration = self._configuration(source_id)
        config_id = UUID(str(configuration["config_version_id"]))
        status = self._workflow.latest_source_status(source_id)
        if status["validation_status"] != "SUCCEEDED":
            self._workflow.request_validation(source_id, config_id, str(uuid4()))
        run_id = self._workflow.request_discovery(source_id, config_id, str(uuid4()))
        discovery = self._workflow.get_discovery(run_id)
        candidate_id = UUID(str(discovery["candidate_id"]))
        items = self._workflow.candidate_structure(candidate_id)
        schemas: dict[str, dict[str, list[dict[str, object]]]] = {}
        for item in items:
            if item["kind"] != "COLUMN":
                continue
            identity = str(item["identity"]).split(".")
            if len(identity) < 3:
                continue
            schema_name, table_name, column_name = identity[-3:]
            schema = schemas.setdefault(schema_name, {})
            columns = schema.setdefault(table_name, [])
            attributes = cast(dict[str, object], item["attributes"])
            columns.append(
                {
                    "name": column_name,
                    "ordinal_position": int(cast(int, item.get("ordinal") or 0)),
                    "data_type": str(attributes.get("native_type")),
                    "nullable": bool(attributes.get("nullable")),
                }
            )
        return {
            "schemas": [
                {
                    "name": schema_name,
                    "tables": [
                        {"name": table_name, "columns": columns}
                        for table_name, columns in tables.items()
                    ],
                }
                for schema_name, tables in schemas.items()
            ],
            "column_count": sum(
                len(columns) for tables in schemas.values() for columns in tables.values()
            ),
            "truncated": False,
            "run_id": str(run_id),
            "candidate_id": str(candidate_id),
            "classification": discovery["change_type"],
            "fingerprint": discovery["fingerprint"],
        }

    def publication_status(self, source_id: UUID) -> dict[str, object]:
        durable = self._workflow.latest_source_status(source_id)
        failures: list[str] = []
        if durable["validation_status"] != "SUCCEEDED":
            failures.append("VALIDATION_REQUIRED")
        if durable["discovery_status"] != "SUCCEEDED":
            failures.append("DISCOVERY_REQUIRED")
        already_published = durable["published_config_version"] is not None
        if already_published:
            failures.append("ALREADY_PUBLISHED")
        return {
            "classification": durable["classification"],
            "can_publish": bool(durable["can_publish"]) and not already_published,
            "failed_gates": failures,
            "validation_status": durable["validation_status"],
            "discovery_status": durable["discovery_status"],
            "published_config_version": durable["published_config_version"],
        }

    def publish_source(self, source_id: UUID, *, idempotency_key: str) -> dict[str, object]:
        configuration = self._configuration(source_id)
        durable = self._workflow.latest_source_status(source_id)
        candidate_id = durable.get("candidate_id")
        if candidate_id is None:
            raise M03WorkflowError(409, "discovery candidate is required")
        receipt = self._workflow.publish_candidate(
            UUID(str(candidate_id)),
            UUID(str(configuration["config_version_id"])),
            False,
            idempotency_key,
        )
        projection = self._source_registry.get_source.execute(source_id, self._context())
        published = self._workflow.latest_source_status(source_id)
        return {
            "status": "PUBLISHED",
            "receipt_id": receipt["manifest_id"] or idempotency_key,
            "source_id": str(source_id),
            "lifecycle": projection.lifecycle.value,
            "published_config_version": published["published_config_version"],
            **receipt,
        }

    def _configuration(self, source_id: UUID) -> dict[str, object]:
        context = self._context()
        self._source_registry.get_source.execute(source_id, context)
        history = self._source_registry.get_config_history.execute(source_id, context)
        if not history:
            raise LookupError("source has no configuration")
        return dict(history[-1])

    def _connection_info(self, configuration: dict[str, object]) -> dict[str, object]:
        endpoint = cast(dict[str, object], configuration["endpoint"])
        identity = self._settings.operational_identity
        expected = (identity.host, identity.port, identity.database)
        actual = (endpoint["host"], endpoint["port"], endpoint["database"])
        if actual != expected:
            raise ValueError("demo credential can only be used with the configured database")
        return {
            "host": endpoint["host"],
            "port": endpoint["port"],
            "dbname": endpoint["database"],
            "user": self._settings.operational_user,
            "password": self._settings.operational_password().get_secret_value(),
            "sslmode": "require",
            "connect_timeout": 5,
        }


def _json_value(value: object) -> object:
    model_dump = getattr(value, "model_dump", None)
    return model_dump(mode="json") if callable(model_dump) else value


def create_demo_app(
    *,
    service: ManagementConsoleService,
    health: HealthService,
    static_dir: Path | None = None,
    workflow: SynchronousPostgreSQLWorkflow | None = None,
) -> FastAPI:
    """Create the opt-in demo app without modifying the production composition root."""
    app = FastAPI(title="Data Platform Management Console Demo", version="0.1.0-demo")
    app.state.m03_workflow = workflow
    app.include_router(m03_router, prefix="/api/v1")
    app.add_exception_handler(SourceRegistryError, source_registry_error_handler)  # type: ignore[arg-type]

    @app.exception_handler(M03WorkflowError)
    def m03_error(_: Request, error: M03WorkflowError) -> JSONResponse:
        return JSONResponse(status_code=error.status_code, content={"detail": error.message})

    @app.exception_handler(RequestValidationError)
    def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        safe_errors = [
            {
                "type": item.get("type", "validation_error"),
                "loc": list(item.get("loc", ())),
                "msg": item.get("msg", "Request validation failed"),
            }
            for item in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    @app.exception_handler(psycopg.Error)
    def provider_error(_: Request, error: psycopg.Error) -> JSONResponse:
        return JSONResponse(
            status_code=502,
            content={
                "code": "POSTGRESQL_UNAVAILABLE",
                "message": "PostgreSQL metadata connection failed",
                "provider_code": error.sqlstate,
            },
        )

    @app.get("/demo/api/health")
    def get_health(response: Response) -> object:
        observation = _json_value(health.execute(uuid4()))
        status = observation.get("status") if isinstance(observation, dict) else None
        response.status_code = 200 if status == "healthy" else 503
        return observation

    @app.get("/demo/api/connection-profile")
    def connection_profile() -> dict[str, object]:
        return service.connection_profile()

    @app.get("/demo/api/sources")
    def list_sources() -> dict[str, object]:
        return {"items": service.list_sources()}

    @app.post("/demo/api/sources", status_code=201)
    def create_source(
        payload: CreatePostgreSQLSourceRequest,
        idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=128),
    ) -> dict[str, Any]:
        return service.create_source(payload, idempotency_key=idempotency_key)

    @app.post("/demo/api/sources/{source_id}/validate")
    def validate_source(source_id: UUID) -> dict[str, object]:
        return service.validate_source(source_id)

    @app.post("/demo/api/sources/{source_id}/discover")
    def discover_source(source_id: UUID) -> dict[str, object]:
        return service.discover_source(source_id)

    @app.get("/demo/api/sources/{source_id}/publication")
    def publication_status(source_id: UUID) -> dict[str, object]:
        return service.publication_status(source_id)

    @app.post("/demo/api/sources/{source_id}/publish")
    def publish_source(
        source_id: UUID,
        idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=128),
    ) -> dict[str, object]:
        return service.publish_source(source_id, idempotency_key=idempotency_key)

    if static_dir is not None and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="management-console")

    return app
