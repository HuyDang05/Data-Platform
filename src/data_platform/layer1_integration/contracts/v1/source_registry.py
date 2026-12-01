"""Reviewed L1-C01 and L1-C02 source registry contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictContract(BaseModel):
    """Base for immutable, strict public contracts."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceType(StrEnum):
    POSTGRESQL = "POSTGRESQL"
    MONGODB = "MONGODB"
    S3_COMPATIBLE = "S3_COMPATIBLE"
    GOOGLE_DRIVE = "GOOGLE_DRIVE"
    REST_OPENAPI = "REST_OPENAPI"
    MCP_SERVER = "MCP_SERVER"


class SourceKind(StrEnum):
    RELATIONAL_DATABASE = "RELATIONAL_DATABASE"
    DOCUMENT_DATABASE = "DOCUMENT_DATABASE"
    OBJECT_FILE_STORAGE = "OBJECT_FILE_STORAGE"
    API = "API"
    AGENT_PROTOCOL = "AGENT_PROTOCOL"


class SourceLifecycle(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"
    ARCHIVED = "ARCHIVED"


class ConfigLifecycle(StrEnum):
    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    PUBLISHED = "PUBLISHED"
    SUPERSEDED = "SUPERSEDED"
    REJECTED = "REJECTED"


class TlsMode(StrEnum):
    REQUIRE = "REQUIRE"
    VERIFY_FULL = "VERIFY_FULL"
    VERIFY_CA = "VERIFY_CA"
    DISABLED_LOCAL_ONLY = "DISABLED_LOCAL_ONLY"


NonEmpty = Annotated[str, Field(min_length=1)]
StringList = list[NonEmpty]


class PostgreSQLEndpoint(StrictContract):
    host: NonEmpty
    port: int = Field(ge=1, le=65535)
    database: NonEmpty
    tls_mode: TlsMode


class PostgreSQLScope(StrictContract):
    include_schemas: Annotated[list[NonEmpty], Field(min_length=1)]
    include_relations: StringList = Field(default_factory=list)
    exclude_relations: StringList = Field(default_factory=list)


class MongoDBEndpoint(StrictContract):
    hosts: list[NonEmpty] | None = None
    srv_host: NonEmpty | None = None
    database: NonEmpty
    tls_mode: TlsMode

    @model_validator(mode="after")
    def hosts_xor_srv(self) -> MongoDBEndpoint:
        if bool(self.hosts) == bool(self.srv_host):
            raise ValueError("exactly one of hosts or srv_host is required")
        return self


class MongoDBScope(StrictContract):
    database: NonEmpty
    include_collections: StringList = Field(default_factory=list)
    exclude_collections: StringList = Field(default_factory=list)
    id_bson_type: Literal["auto", "objectId", "string", "int", "long", "uuid"] = "auto"


class S3Endpoint(StrictContract):
    endpoint_url: Annotated[str, Field(pattern=r"^https://")]
    region: NonEmpty
    bucket: NonEmpty
    addressing_style: Literal["PATH", "VIRTUAL_HOST"]


class S3Scope(StrictContract):
    bucket: NonEmpty
    prefixes: StringList = Field(default_factory=list)
    include_globs: StringList = Field(default_factory=list)
    exclude_globs: StringList = Field(default_factory=list)


class GoogleDriveEndpoint(StrictContract):
    shared_drive_id: NonEmpty | None = None
    # Retained only for reading historical v1 records.
    drive_id: NonEmpty | None = None
    root_folder_id: NonEmpty | None = None

    @model_validator(mode="after")
    def one_drive_locator(self) -> GoogleDriveEndpoint:
        if (
            sum(bool(item) for item in (self.shared_drive_id, self.drive_id, self.root_folder_id))
            > 1
        ):
            raise ValueError("Google Drive endpoint identifiers are mutually exclusive")
        return self


class GoogleDriveScope(StrictContract):
    root_folder_ids: Annotated[list[NonEmpty], Field(min_length=1)]
    include_mime_types: Annotated[list[NonEmpty], Field(min_length=1)]
    include_shared_drives: bool
    recursive: bool = True
    include_shortcuts: bool = False
    max_depth: int = Field(default=20, ge=1, le=100)


class RestOpenApiEndpoint(StrictContract):
    base_url: Annotated[str, Field(pattern=r"^https://")]
    openapi_url: Annotated[str, Field(pattern=r"^https://")] | None = None
    openapi_inline_ref: NonEmpty | None = None

    @model_validator(mode="after")
    def openapi_url_xor_ref(self) -> RestOpenApiEndpoint:
        if bool(self.openapi_url) == bool(self.openapi_inline_ref):
            raise ValueError("exactly one of openapi_url or openapi_inline_ref is required")
        return self


class RestOpenApiScope(StrictContract):
    allow_methods: Annotated[list[Literal["GET", "POST"]], Field(min_length=1)]
    allow_operations: Annotated[list[NonEmpty], Field(min_length=1)]


class McpServerEndpoint(StrictContract):
    server_url: Annotated[str, Field(pattern=r"^https://")]
    transport: Literal["STREAMABLE_HTTP"]


class McpServerScope(StrictContract):
    allow_resource_uri_patterns: StringList = Field(default_factory=list)
    allow_tool_names: StringList = Field(default_factory=list)
    allow_prompt_names: StringList = Field(default_factory=list)


Endpoint = (
    PostgreSQLEndpoint
    | MongoDBEndpoint
    | S3Endpoint
    | GoogleDriveEndpoint
    | RestOpenApiEndpoint
    | McpServerEndpoint
)
Scope = (
    PostgreSQLScope | MongoDBScope | S3Scope | GoogleDriveScope | RestOpenApiScope | McpServerScope
)


class AdapterPin(StrictContract):
    key: NonEmpty
    version: NonEmpty
    checksum: NonEmpty


class SourceRegistrationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    source_id: UUID
    organization_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")]
    source_key: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{2,63}$")]
    display_name: Annotated[str, Field(min_length=3, max_length=120)]
    source_type: SourceType
    source_kind: SourceKind
    lifecycle: SourceLifecycle
    technical_owner_id: Annotated[str, Field(min_length=1, max_length=128)]
    business_owner_id: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    published_config_version_id: UUID | None = None
    row_version: int = Field(ge=1)
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def normalize_datetimes(self) -> SourceRegistrationV1:
        for value in (self.created_at, self.updated_at):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("timestamps must be timezone-aware")
            value.astimezone(UTC)
        return self


class SourceConfigVersionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    config_version_id: UUID
    source_id: UUID
    organization_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")]
    version_no: int = Field(ge=1)
    status: ConfigLifecycle
    source_type: SourceType
    endpoint: Endpoint
    scope: Scope
    credential_ref_id: UUID
    credential_type: Annotated[str, Field(min_length=1, max_length=64)]
    tls_profile_ref: Annotated[str, Field(max_length=128)] | None = None
    adapter_pin: AdapterPin | None = None
    change_summary: Annotated[str, Field(min_length=1, max_length=500)]
    created_by: Annotated[str, Field(min_length=1, max_length=128)]
    created_at: datetime

    @model_validator(mode="after")
    def endpoint_and_scope_match_type(self) -> SourceConfigVersionV1:
        expected: dict[SourceType, tuple[type[StrictContract], type[StrictContract]]] = {
            SourceType.POSTGRESQL: (PostgreSQLEndpoint, PostgreSQLScope),
            SourceType.MONGODB: (MongoDBEndpoint, MongoDBScope),
            SourceType.S3_COMPATIBLE: (S3Endpoint, S3Scope),
            SourceType.GOOGLE_DRIVE: (GoogleDriveEndpoint, GoogleDriveScope),
            SourceType.REST_OPENAPI: (RestOpenApiEndpoint, RestOpenApiScope),
            SourceType.MCP_SERVER: (McpServerEndpoint, McpServerScope),
        }
        endpoint_type, scope_type = expected[self.source_type]
        if not isinstance(self.endpoint, endpoint_type) or not isinstance(self.scope, scope_type):
            raise ValueError("endpoint and scope must match source_type")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return self
