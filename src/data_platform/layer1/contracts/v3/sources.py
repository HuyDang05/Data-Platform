"""Discriminated v3 source, configuration, and scope contracts."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, RootModel, field_validator, model_validator

from data_platform.layer1.contracts.v3.common import StrictLayer1V3Contract
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    DiscoveryScope,
    DiscoveryScopeLike,
    FileDiscoveryScope,
)
from data_platform.layer1.domain.source import (
    FileCollectionConfiguration,
    ProtocolSourceConfiguration,
    RegisteredSource,
    SourceConfiguration,
    SourceConfigurationLike,
)

Producer = Literal["developer-cli", "contract-test"]
_CREDENTIAL_REFERENCE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://[^\s?#@]+$")
HttpMethod = Literal["GET", "HEAD", "OPTIONS", "TRACE", "POST", "PUT", "PATCH", "DELETE"]
CapabilityKindName = Literal["RESOURCE", "RESOURCE_TEMPLATE", "TOOL"]


class PostgresqlConfiguration(StrictLayer1V3Contract):
    configuration_kind: Literal["POSTGRESQL"]
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    database_name: str = Field(min_length=1, max_length=63)
    credential_ref: str = Field(min_length=1, max_length=256)
    ssl_mode: Literal["disable", "prefer", "require"]


class PdfConfiguration(StrictLayer1V3Contract):
    configuration_kind: Literal["S3_COMPATIBLE_PDF"]
    endpoint_origin: str = Field(min_length=1, max_length=2048)
    bucket: str = Field(min_length=1, max_length=255)
    root_prefix: str = Field(max_length=1024)
    credential_ref: str = Field(min_length=1, max_length=256)

    @field_validator("credential_ref")
    @classmethod
    def credential_must_be_an_opaque_reference(cls, value: str) -> str:
        if _CREDENTIAL_REFERENCE.fullmatch(value) is None:
            raise ValueError("credential_ref must be an opaque reference")
        return value


class ManagedDocumentReference(StrictLayer1V3Contract):
    reference_kind: Literal["MANAGED_OBJECT"]
    reference: str = Field(min_length=1, max_length=2048)


class HttpsDocumentReference(StrictLayer1V3Contract):
    reference_kind: Literal["HTTPS"]
    reference: str = Field(min_length=1, max_length=2048, pattern=r"^https://")


DocumentReference = Annotated[
    ManagedDocumentReference | HttpsDocumentReference,
    Field(discriminator="reference_kind"),
]


class ExternalReferencePolicy(StrictLayer1V3Contract):
    allow_relative: Literal[True] = True
    allowed_origins: tuple[str, ...] = Field(max_length=20)


class OpenApiBudgets(StrictLayer1V3Contract):
    max_document_bytes: int = Field(ge=1, le=10_485_760)
    max_total_bytes: int = Field(ge=1, le=52_428_800)
    max_documents: int = Field(ge=1, le=100)
    max_reference_depth: int = Field(ge=1, le=64)


class OpenApiConfiguration(StrictLayer1V3Contract):
    configuration_kind: Literal["OPENAPI"]
    profile: Literal["3.1.1"] = "3.1.1"
    document_reference: DocumentReference
    service_base_url_override: str | None = Field(default=None, max_length=2048)
    credential_ref: str | None = Field(default=None, min_length=1, max_length=256)
    external_reference_policy: ExternalReferencePolicy
    budgets: OpenApiBudgets

    @field_validator("credential_ref")
    @classmethod
    def credential_must_be_opaque_when_present(cls, value: str | None) -> str | None:
        if value is not None and _CREDENTIAL_REFERENCE.fullmatch(value) is None:
            raise ValueError("credential_ref must be an opaque reference")
        return value


class McpLimits(StrictLayer1V3Contract):
    max_pages: int = Field(ge=1, le=1000)
    max_items: int = Field(ge=1, le=100_000)
    max_response_bytes: int = Field(ge=1, le=10_485_760)


class McpHttpConfiguration(StrictLayer1V3Contract):
    configuration_kind: Literal["MCP_STREAMABLE_HTTP"]
    protocol_profile: Literal["2025-11-25"] = "2025-11-25"
    endpoint: str = Field(min_length=1, max_length=2048, pattern=r"^https://")
    credential_ref: str | None = Field(default=None, min_length=1, max_length=256)
    limits: McpLimits
    policy_version: str = Field(min_length=1, max_length=64)


class McpStdioConfiguration(StrictLayer1V3Contract):
    configuration_kind: Literal["MCP_TRUSTED_STDIO"]
    protocol_profile: Literal["2025-11-25"] = "2025-11-25"
    server_definition_ref: str = Field(min_length=1, max_length=256)
    credential_ref: str | None = Field(default=None, min_length=1, max_length=256)
    limits: McpLimits
    policy_version: str = Field(min_length=1, max_length=64)

    @field_validator("server_definition_ref")
    @classmethod
    def server_definition_must_not_be_a_shell_string(cls, value: str) -> str:
        if any(character.isspace() for character in value) or any(
            character in value for character in ("|", ";", "&", "`", "$")
        ):
            raise ValueError("server_definition_ref must be an opaque reference")
        return value


SourceConfigurationInput = Annotated[
    PostgresqlConfiguration
    | PdfConfiguration
    | OpenApiConfiguration
    | McpHttpConfiguration
    | McpStdioConfiguration,
    Field(discriminator="configuration_kind"),
]


class RelationalScopeRule(StrictLayer1V3Contract):
    effect: Literal["ALLOW", "DENY"]
    schema_pattern: str = Field(min_length=1, max_length=128)
    object_pattern: str = Field(min_length=1, max_length=128)
    object_types: tuple[Literal["TABLE", "VIEW"], ...] = Field(min_length=1)


class RelationalScope(StrictLayer1V3Contract):
    scope_kind: Literal["RELATIONAL"]
    rules: tuple[RelationalScopeRule, ...] = Field(min_length=1)


class FileScopeRuleContract(StrictLayer1V3Contract):
    effect: Literal["ALLOW", "DENY"]
    path_pattern: str = Field(min_length=1, max_length=1024)


class FileScope(StrictLayer1V3Contract):
    scope_kind: Literal["FILE_PATH"]
    rules: tuple[FileScopeRuleContract, ...] = Field(min_length=1)


class ApiOperationScopeRule(StrictLayer1V3Contract):
    effect: Literal["ALLOW", "DENY"]
    path_pattern: str | None = Field(default=None, min_length=1, max_length=1024)
    methods: tuple[HttpMethod, ...] = ()
    tags: tuple[str, ...] = ()

    @model_validator(mode="after")
    def require_at_least_one_selector(self) -> ApiOperationScopeRule:
        if self.path_pattern is None and not self.methods and not self.tags:
            raise ValueError("API operation scope rule requires at least one selector")
        return self


class ApiOperationScope(StrictLayer1V3Contract):
    scope_kind: Literal["API_OPERATION"]
    rules: tuple[ApiOperationScopeRule, ...] = Field(min_length=1)


class McpCapabilityScopeRule(StrictLayer1V3Contract):
    effect: Literal["ALLOW", "DENY"]
    capability_kinds: tuple[CapabilityKindName, ...] = Field(min_length=1)
    identity_pattern: str | None = Field(default=None, max_length=2048)


class McpCapabilityScope(StrictLayer1V3Contract):
    scope_kind: Literal["MCP_CAPABILITY"]
    rules: tuple[McpCapabilityScopeRule, ...] = Field(min_length=1)


DiscoveryScopeInput = Annotated[
    RelationalScope | FileScope | ApiOperationScope | McpCapabilityScope,
    Field(discriminator="scope_kind"),
]


class PostgresqlSourceCreate(StrictLayer1V3Contract):
    schema_version: Literal["3.0"]
    producer: Producer
    source_type: Literal["POSTGRESQL"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    configuration: PostgresqlConfiguration
    scope: RelationalScope


class PdfSourceCreate(StrictLayer1V3Contract):
    schema_version: Literal["3.0"]
    producer: Producer
    source_type: Literal["PDF_COLLECTION"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    configuration: PdfConfiguration
    scope: FileScope


class RestApiSourceCreate(StrictLayer1V3Contract):
    schema_version: Literal["3.0"]
    producer: Producer
    source_type: Literal["REST_API"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=4096)
    owner: str = Field(min_length=1, max_length=128)
    configuration: OpenApiConfiguration
    scope: ApiOperationScope


class McpSourceCreate(StrictLayer1V3Contract):
    schema_version: Literal["3.0"]
    producer: Producer
    source_type: Literal["MCP"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=4096)
    owner: str = Field(min_length=1, max_length=128)
    configuration: Annotated[
        McpHttpConfiguration | McpStdioConfiguration,
        Field(discriminator="configuration_kind"),
    ]
    scope: McpCapabilityScope


class SourceCreate(
    RootModel[
        Annotated[
            PostgresqlSourceCreate | PdfSourceCreate | RestApiSourceCreate | McpSourceCreate,
            Field(discriminator="source_type"),
        ]
    ]
):
    """Top-level source union selected solely by source_type."""


class ConfigurationUpdate(StrictLayer1V3Contract):
    schema_version: Literal["3.0"]
    producer: Producer
    configuration: SourceConfigurationInput


class ScopeUpdate(StrictLayer1V3Contract):
    schema_version: Literal["3.0"]
    producer: Producer
    scope: DiscoveryScopeInput


class SourceSummaryV3(StrictLayer1V3Contract):
    schema_version: Literal["3.0"] = "3.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    source_id: UUID
    name: str
    source_type: Literal["POSTGRESQL", "PDF_COLLECTION", "REST_API", "MCP"]
    lifecycle: Literal["DRAFT", "ACTIVE", "DISABLED"]
    health: Literal["UNKNOWN", "HEALTHY", "UNHEALTHY"]
    configuration_version: int = Field(ge=1)
    scope_version: int = Field(ge=1)
    latest_connection_run_id: UUID | None = None
    latest_discovery_run_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)

    @classmethod
    def from_domain(cls, source: RegisteredSource) -> SourceSummaryV3:
        return cls(
            source_id=source.id,
            name=source.display_name,
            source_type=source.source_type.value,
            lifecycle=source.lifecycle.value,
            health=source.health.value,
            configuration_version=source.current_configuration_version,
            scope_version=source.current_scope_version,
            latest_connection_run_id=source.latest_connection_run_id,
            latest_discovery_run_id=source.latest_discovery_run_id,
            created_at=source.first_created_at,
            updated_at=source.updated_at,
        )


class SourceDetailV3(StrictLayer1V3Contract):
    source: SourceSummaryV3
    owner: str | None = None
    description: str | None = None
    configuration: SourceConfigurationInput
    scope: DiscoveryScopeInput
    scope_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")

    @classmethod
    def from_domain(
        cls,
        source: RegisteredSource,
        configuration: SourceConfigurationLike,
        scope: DiscoveryScopeLike,
        *,
        owner: str | None = None,
    ) -> SourceDetailV3:
        return cls(
            source=SourceSummaryV3.from_domain(source),
            owner=owner,
            description=source.description,
            configuration=_configuration_contract(configuration),
            scope=_scope_contract(scope),
            scope_fingerprint=scope.fingerprint,
        )


def _configuration_contract(configuration: SourceConfigurationLike) -> SourceConfigurationInput:
    if isinstance(configuration, ProtocolSourceConfiguration):
        payload = dict(configuration.payload)
        if configuration.configuration_kind.value == "OPENAPI":
            return OpenApiConfiguration.model_validate(
                {
                    "configuration_kind": "OPENAPI",
                    "profile": configuration.profile,
                    **payload,
                    "credential_ref": configuration.credential_ref,
                }
            )
        if configuration.configuration_kind.value == "MCP_STREAMABLE_HTTP":
            return McpHttpConfiguration.model_validate(
                {
                    "configuration_kind": "MCP_STREAMABLE_HTTP",
                    "protocol_profile": configuration.profile,
                    **payload,
                    "credential_ref": configuration.credential_ref,
                }
            )
        return McpStdioConfiguration.model_validate(
            {
                "configuration_kind": "MCP_TRUSTED_STDIO",
                "protocol_profile": configuration.profile,
                **payload,
                "credential_ref": configuration.credential_ref,
            }
        )
    if isinstance(configuration, FileCollectionConfiguration):
        return PdfConfiguration(
            configuration_kind="S3_COMPATIBLE_PDF",
            endpoint_origin=configuration.endpoint_origin,
            bucket=configuration.bucket,
            root_prefix=configuration.root_prefix,
            credential_ref=configuration.credential_ref,
        )
    if not isinstance(configuration, SourceConfiguration):
        raise ValueError("unsupported source configuration")
    return PostgresqlConfiguration(
        configuration_kind="POSTGRESQL",
        host=configuration.host,
        port=configuration.port,
        database_name=configuration.database_name,
        credential_ref=configuration.credential_ref,
        ssl_mode=configuration.ssl_mode.value,
    )


def _scope_contract(scope: DiscoveryScopeLike) -> DiscoveryScopeInput:
    if isinstance(scope, CapabilityDiscoveryScope):
        if scope.scope_kind.value == "API_OPERATION":
            return ApiOperationScope(
                scope_kind="API_OPERATION",
                rules=tuple(
                    ApiOperationScopeRule(
                        effect=rule.effect.value,
                        path_pattern=rule.path_pattern,
                        methods=tuple(rule.methods),  # type: ignore[arg-type]
                        tags=rule.tags,
                    )
                    for rule in scope.rules
                ),
            )
        return McpCapabilityScope(
            scope_kind="MCP_CAPABILITY",
            rules=tuple(
                McpCapabilityScopeRule(
                    effect=rule.effect.value,
                    capability_kinds=tuple(item.value for item in rule.capability_kinds),  # type: ignore[arg-type]
                    identity_pattern=rule.identity_pattern,
                )
                for rule in scope.rules
            ),
        )
    if isinstance(scope, FileDiscoveryScope):
        return FileScope(
            scope_kind="FILE_PATH",
            rules=tuple(
                FileScopeRuleContract(effect=rule.effect.value, path_pattern=rule.path_pattern)
                for rule in scope.rules
            ),
        )
    if not isinstance(scope, DiscoveryScope):
        raise ValueError("unsupported discovery scope")
    return RelationalScope(
        scope_kind="RELATIONAL",
        rules=tuple(
            RelationalScopeRule(
                effect=rule.effect.value,
                schema_pattern=rule.schema_pattern,
                object_pattern=rule.object_pattern,
                object_types=tuple(item.value for item in rule.object_types),  # type: ignore[arg-type]
            )
            for rule in scope.rules
        ),
    )
