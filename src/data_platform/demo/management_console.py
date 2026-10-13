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
from data_platform.layer1.connector_adapters.infrastructure.postgresql.validation_discovery import (
    PostgreSQLValidationDiscoveryAdapter,
)
from data_platform.layer1.source_registry.api.errors import source_registry_error_handler
from data_platform.layer1.source_registry.application.commands._support import projection_body
from data_platform.layer1.source_registry.application.commands.publish_config_version import (
    PublishConfigVersionInput,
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
from data_platform.layer1.source_registry.application.ports.facts import PublishFact
from data_platform.layer1.source_registry.application.projections import SourceFilter
from data_platform.layer1.source_registry.composition import SourceRegistryContainer
from data_platform.layer1.source_registry.domain.endpoints import PostgreSQLEndpoint
from data_platform.layer1.source_registry.domain.enums import SourceType, TlsMode
from data_platform.layer1.source_registry.domain.errors import SourceRegistryError
from data_platform.layer1.source_registry.domain.identifiers import DisplayName, OwnerId, SourceKey
from data_platform.layer1.source_registry.domain.scopes import PostgreSQLScope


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


class DemoPublishFactStore(Protocol):
    def record_validation(self, source_id: UUID, config_id: UUID, fact_id: UUID) -> None: ...

    def record_discovery(self, source_id: UUID, config_id: UUID, fact_id: UUID) -> None: ...

    def get_publish_fact(self, source_id: UUID, config_id: UUID) -> PublishFact | None: ...


class DemoManagementService:
    """Synchronous demo orchestration over real M01 persistence and PostgreSQL metadata I/O."""

    def __init__(
        self,
        source_registry: SourceRegistryContainer,
        settings: EnvironmentConfiguration,
        adapter: PostgreSQLValidationDiscoveryAdapter,
        publish_facts: DemoPublishFactStore,
    ) -> None:
        self._source_registry = source_registry
        self._settings = settings
        self._adapter = adapter
        self._publish_facts = publish_facts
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
                        tls_mode=TlsMode.VERIFY_FULL,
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
        if existing.get("business_owner_id") is not None:
            return existing
        source_id = UUID(str(existing["source_id"]))
        context = self._context()
        projection = self._source_registry.get_source.execute(source_id, context)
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
        return result.body

    def validate_source(self, source_id: UUID) -> dict[str, object]:
        configuration = self._configuration(source_id)
        result = self._adapter.validate(self._connection_info(configuration))
        if result.get("status") == "AVAILABLE":
            self._publish_facts.record_validation(
                source_id, UUID(str(configuration["config_version_id"])), uuid4()
            )
        return result

    def discover_source(self, source_id: UUID) -> dict[str, object]:
        configuration = self._configuration(source_id)
        scope = cast(dict[str, object], configuration["scope"])
        configured_schemas = cast(list[object], scope["include_schemas"])
        include_schemas = tuple(str(value) for value in configured_schemas)
        rows = self._adapter.discover(
            self._connection_info(configuration),
            include_schemas=include_schemas,
            page_size=1000,
        )
        self._publish_facts.record_discovery(
            source_id, UUID(str(configuration["config_version_id"])), uuid4()
        )
        schemas: dict[str, dict[str, list[dict[str, object]]]] = {}
        for schema_name, table_name, column_name, ordinal, data_type, nullable in rows:
            schema = schemas.setdefault(str(schema_name), {})
            columns = schema.setdefault(str(table_name), [])
            columns.append(
                {
                    "name": str(column_name),
                    "ordinal_position": int(cast(int, ordinal)),
                    "data_type": str(data_type),
                    "nullable": str(nullable) == "YES",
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
            "column_count": len(rows),
            "truncated": len(rows) == 1000,
        }

    def publication_status(self, source_id: UUID) -> dict[str, object]:
        context = self._context()
        projection = self._source_registry.get_source.execute(source_id, context)
        configuration = self._configuration(source_id)
        config_id = UUID(str(configuration["config_version_id"]))
        fact = self._publish_facts.get_publish_fact(source_id, config_id)
        failures: list[str] = []
        if fact is None or not fact.validation_succeeded:
            failures.append("VALIDATION_REQUIRED")
        if fact is None or not fact.discovery_succeeded:
            failures.append("DISCOVERY_REQUIRED")
        already_published = projection.published_config_version == configuration["version_no"]
        if already_published:
            failures.append("ALREADY_PUBLISHED")
        return {
            "classification": "NO_CHANGE" if already_published else "INITIAL",
            "can_publish": not failures,
            "failed_gates": failures,
            "validation_status": (
                "SUCCEEDED" if fact is not None and fact.validation_succeeded else "PENDING"
            ),
            "discovery_status": (
                "SUCCEEDED" if fact is not None and fact.discovery_succeeded else "PENDING"
            ),
            "published_config_version": projection.published_config_version,
        }

    def publish_source(self, source_id: UUID, *, idempotency_key: str) -> dict[str, object]:
        context = self._context()
        projection = self._source_registry.get_source.execute(source_id, context)
        configuration = self._configuration(source_id)
        result = self._source_registry.publish_config_version.execute(
            PublishConfigVersionInput(
                source_id,
                int(cast(int | str, configuration["version_no"])),
            ),
            CommandMetadata(
                context=context,
                idempotency_key=idempotency_key,
                occurred_at=self._source_registry.clock.now(),
                if_match=projection.etag,
            ),
        )
        return {
            "status": "PUBLISHED",
            "receipt_id": idempotency_key,
            "source_id": result.body["source_id"],
            "lifecycle": result.body["lifecycle"],
            "published_config_version": result.body["published_config_version"],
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
    *, service: ManagementConsoleService, health: HealthService, static_dir: Path | None = None
) -> FastAPI:
    """Create the opt-in demo app without modifying the production composition root."""
    app = FastAPI(title="Data Platform Management Console Demo", version="0.1.0-demo")
    app.add_exception_handler(SourceRegistryError, source_registry_error_handler)  # type: ignore[arg-type]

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
