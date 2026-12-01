"""Strict HTTP schemas and mapping into framework-free application inputs."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from data_platform.layer1_integration.contracts.v1.source_registry import (
    Endpoint as ContractEndpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    GoogleDriveEndpoint as ContractGoogleDriveEndpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    GoogleDriveScope as ContractGoogleDriveScope,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    McpServerEndpoint as ContractMcpServerEndpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    McpServerScope as ContractMcpServerScope,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    MongoDBEndpoint as ContractMongoDBEndpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    MongoDBScope as ContractMongoDBScope,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    PostgreSQLEndpoint as ContractPostgreSQLEndpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    PostgreSQLScope as ContractPostgreSQLScope,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    RestOpenApiEndpoint as ContractRestOpenApiEndpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    RestOpenApiScope as ContractRestOpenApiScope,
)
from data_platform.layer1_integration.contracts.v1.source_registry import (
    S3Endpoint as ContractS3Endpoint,
)
from data_platform.layer1_integration.contracts.v1.source_registry import S3Scope as ContractS3Scope
from data_platform.layer1_integration.contracts.v1.source_registry import Scope as ContractScope
from data_platform.layer1_integration.contracts.v1.source_registry import (
    SourceType as ContractSourceType,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    ConfigurationInput,
)
from data_platform.layer1_integration.m01_source_registry.domain.endpoints import (
    GoogleDriveEndpoint,
    McpServerEndpoint,
    MongoDBEndpoint,
    PostgreSQLEndpoint,
    RestOpenApiEndpoint,
    S3Endpoint,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import SourceType, TlsMode
from data_platform.layer1_integration.m01_source_registry.domain.scopes import (
    GoogleDriveScope,
    McpServerScope,
    MongoDBScope,
    PostgreSQLScope,
    RestOpenApiScope,
    S3Scope,
)


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterSourceRequest(StrictRequest):
    source_key: str
    display_name: str
    source_type: ContractSourceType
    endpoint: ContractEndpoint
    scope: ContractScope
    credential_ref_id: UUID
    tls_profile_ref: str | None = None
    technical_owner_id: str
    business_owner_id: str | None = None


class CreateConfigVersionRequest(StrictRequest):
    source_type: ContractSourceType
    endpoint: ContractEndpoint
    scope: ContractScope
    credential_ref_id: UUID
    tls_profile_ref: str | None = None
    change_summary: Annotated[str, Field(min_length=1, max_length=500)]


class UpdateSourceRequest(StrictRequest):
    display_name: Annotated[str, Field(min_length=3, max_length=120)] | None = None
    technical_owner_id: str | None = None
    business_owner_id: str | None = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> UpdateSourceRequest:
        if not self.model_fields_set:
            raise ValueError("at least one metadata field is required")
        return self


class DisableSourceRequest(StrictRequest):
    reason: Annotated[str, Field(min_length=10, max_length=500)]


class ArchiveSourceRequest(StrictRequest):
    confirmation_token: Annotated[str, Field(min_length=20, max_length=512)]


def _endpoint(value: ContractEndpoint) -> object:
    data = value.model_dump(mode="python")
    if "tls_mode" in data:
        data["tls_mode"] = TlsMode(data["tls_mode"])
    if isinstance(value, ContractPostgreSQLEndpoint):
        return PostgreSQLEndpoint(**data)
    if isinstance(value, ContractMongoDBEndpoint):
        data["hosts"] = tuple(data.get("hosts") or ())
        return MongoDBEndpoint(**data)
    if isinstance(value, ContractS3Endpoint):
        return S3Endpoint(**data)
    if isinstance(value, ContractGoogleDriveEndpoint):
        return GoogleDriveEndpoint(**data)
    if isinstance(value, ContractRestOpenApiEndpoint):
        return RestOpenApiEndpoint(**data)
    if isinstance(value, ContractMcpServerEndpoint):
        return McpServerEndpoint(**data)
    raise TypeError("unsupported endpoint")


def _scope(value: ContractScope) -> object:
    data = value.model_dump(mode="python")
    for key, item in tuple(data.items()):
        if isinstance(item, list):
            data[key] = tuple(item)
    if isinstance(value, ContractPostgreSQLScope):
        return PostgreSQLScope(**data)
    if isinstance(value, ContractMongoDBScope):
        return MongoDBScope(**data)
    if isinstance(value, ContractS3Scope):
        return S3Scope(**data)
    if isinstance(value, ContractGoogleDriveScope):
        return GoogleDriveScope(**data)
    if isinstance(value, ContractRestOpenApiScope):
        return RestOpenApiScope(**data)
    if isinstance(value, ContractMcpServerScope):
        return McpServerScope(**data)
    raise TypeError("unsupported scope")


def to_configuration_input(
    *,
    source_type: ContractSourceType,
    endpoint: ContractEndpoint,
    scope: ContractScope,
    credential_ref_id: UUID,
    tls_profile_ref: str | None,
) -> ConfigurationInput:
    return ConfigurationInput(
        source_type=SourceType(source_type.value),
        endpoint=_endpoint(endpoint),  # type: ignore[arg-type]
        scope=_scope(scope),  # type: ignore[arg-type]
        credential_ref_id=credential_ref_id,
        tls_profile_ref=tls_profile_ref,
    )
