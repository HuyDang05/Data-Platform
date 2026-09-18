"""Discriminated v2 source, configuration, and scope contracts."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from pydantic import Field, RootModel, field_validator, model_validator

from data_platform.layer1.contracts.v2.common import StrictLayer1V2Contract
from data_platform.layer1.domain.scope import (
    DiscoveryScope,
    DiscoveryScopeLike,
    FileDiscoveryScope,
    FileScopeRule,
    ScopeEffect,
)
from data_platform.layer1.domain.source import (
    FileCollectionConfiguration,
    RegisteredSource,
    SourceConfiguration,
    SourceConfigurationLike,
)

Producer = Literal["developer-cli", "contract-test"]
_CREDENTIAL_REFERENCE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://[^\s?#@]+$")


class PostgresqlConfiguration(StrictLayer1V2Contract):
    configuration_kind: Literal["POSTGRESQL"]
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    database_name: str = Field(min_length=1, max_length=63)
    credential_ref: str = Field(min_length=1, max_length=256)
    ssl_mode: Literal["disable", "prefer", "require"]


class PdfCollectionConfiguration(StrictLayer1V2Contract):
    configuration_kind: Literal["S3_COMPATIBLE_PDF"]
    endpoint_origin: str = Field(min_length=1, max_length=2048)
    bucket: str = Field(min_length=1, max_length=255)
    root_prefix: str = Field(max_length=1024)
    region: str | None = Field(default=None, max_length=64)
    addressing_style: Literal["path"]
    credential_ref: str = Field(min_length=1, max_length=256)

    @field_validator("credential_ref")
    @classmethod
    def credential_must_be_an_opaque_reference(cls, value: str) -> str:
        if _CREDENTIAL_REFERENCE.fullmatch(value) is None:
            raise ValueError("credential_ref must be an opaque reference")
        return value


SourceConfigurationInput = Annotated[
    PostgresqlConfiguration | PdfCollectionConfiguration,
    Field(discriminator="configuration_kind"),
]


class RelationalScopeRule(StrictLayer1V2Contract):
    effect: Literal["ALLOW", "DENY"]
    schema_pattern: str = Field(min_length=1, max_length=128)
    object_pattern: str = Field(min_length=1, max_length=128)
    object_types: tuple[Literal["TABLE", "VIEW"], ...] = Field(min_length=1)

    @field_validator("object_types")
    @classmethod
    def object_types_must_be_unique(
        cls, value: tuple[Literal["TABLE", "VIEW"], ...]
    ) -> tuple[Literal["TABLE", "VIEW"], ...]:
        if len(value) != len(set(value)):
            raise ValueError("object_types must be unique")
        return value


class RelationalScope(StrictLayer1V2Contract):
    scope_kind: Literal["RELATIONAL"]
    rules: tuple[RelationalScopeRule, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_allow_rule(self) -> RelationalScope:
        if not any(rule.effect == "ALLOW" for rule in self.rules):
            raise ValueError("scope requires at least one ALLOW rule")
        return self


class FileScopeRuleContract(StrictLayer1V2Contract):
    effect: Literal["ALLOW", "DENY"]
    path_pattern: str = Field(min_length=1, max_length=1024)

    def to_domain(self) -> FileScopeRule:
        return FileScopeRule(ScopeEffect(self.effect), self.path_pattern)


class FileScope(StrictLayer1V2Contract):
    scope_kind: Literal["FILE_PATH"]
    candidate_type: Literal["PDF"]
    rules: tuple[FileScopeRuleContract, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_allow_rule(self) -> FileScope:
        if not any(rule.effect == "ALLOW" for rule in self.rules):
            raise ValueError("scope requires at least one ALLOW rule")
        return self


DiscoveryScopeInput = Annotated[
    RelationalScope | FileScope,
    Field(discriminator="scope_kind"),
]


class PostgresqlSourceCreate(StrictLayer1V2Contract):
    schema_version: Literal["2.0"]
    producer: Producer
    source_type: Literal["POSTGRESQL"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    configuration: PostgresqlConfiguration
    scope: RelationalScope


class PdfCollectionSourceCreate(StrictLayer1V2Contract):
    schema_version: Literal["2.0"]
    producer: Producer
    source_type: Literal["PDF_COLLECTION"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    configuration: PdfCollectionConfiguration
    scope: FileScope


class SourceCreate(
    RootModel[
        Annotated[
            PostgresqlSourceCreate | PdfCollectionSourceCreate,
            Field(discriminator="source_type"),
        ]
    ]
):
    """Top-level source union selected solely by source_type."""


class SourceConfigurationUpdate(StrictLayer1V2Contract):
    schema_version: Literal["2.0"]
    producer: Producer
    configuration: SourceConfigurationInput


class DiscoveryScopeUpdate(StrictLayer1V2Contract):
    schema_version: Literal["2.0"]
    producer: Producer
    scope: DiscoveryScopeInput


class SourceSummaryV2(StrictLayer1V2Contract):
    schema_version: Literal["2.0"] = "2.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    source_id: UUID
    name: str
    source_type: Literal["POSTGRESQL", "PDF_COLLECTION"]
    lifecycle: Literal["DRAFT", "ACTIVE"]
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
    def from_domain(cls, source: RegisteredSource) -> SourceSummaryV2:
        return cls(
            source_id=source.id,
            name=source.display_name,
            source_type=cast(Literal["POSTGRESQL", "PDF_COLLECTION"], source.source_type.value),
            lifecycle=source.lifecycle.value,
            health=source.health.value,
            configuration_version=source.current_configuration_version,
            scope_version=source.current_scope_version,
            latest_connection_run_id=source.latest_connection_run_id,
            latest_discovery_run_id=source.latest_discovery_run_id,
            created_at=source.first_created_at,
            updated_at=source.updated_at,
        )


class SourceDetailV2(StrictLayer1V2Contract):
    source: SourceSummaryV2
    description: str | None
    configuration: SourceConfigurationInput
    scope: DiscoveryScopeInput
    scope_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")

    @classmethod
    def from_domain(
        cls,
        source: RegisteredSource,
        configuration: SourceConfigurationLike,
        scope: DiscoveryScopeLike,
    ) -> SourceDetailV2:
        return cls(
            source=SourceSummaryV2.from_domain(source),
            description=source.description,
            configuration=_configuration_contract(configuration),
            scope=_scope_contract(scope),
            scope_fingerprint=scope.fingerprint,
        )


def _configuration_contract(
    configuration: SourceConfigurationLike,
) -> PostgresqlConfiguration | PdfCollectionConfiguration:
    if isinstance(configuration, FileCollectionConfiguration):
        return PdfCollectionConfiguration(
            configuration_kind="S3_COMPATIBLE_PDF",
            endpoint_origin=configuration.endpoint_origin,
            bucket=configuration.bucket,
            root_prefix=configuration.root_prefix,
            region=configuration.region,
            addressing_style=configuration.addressing_style.value,
            credential_ref=configuration.credential_ref,
        )
    if not isinstance(configuration, SourceConfiguration):
        raise ValueError("v2 configuration mapping does not support protocol sources")
    return PostgresqlConfiguration(
        configuration_kind="POSTGRESQL",
        host=configuration.host,
        port=configuration.port,
        database_name=configuration.database_name,
        credential_ref=configuration.credential_ref,
        ssl_mode=configuration.ssl_mode.value,
    )


def _scope_contract(scope: DiscoveryScopeLike) -> RelationalScope | FileScope:
    if isinstance(scope, FileDiscoveryScope):
        return FileScope(
            scope_kind="FILE_PATH",
            candidate_type="PDF",
            rules=tuple(
                FileScopeRuleContract(
                    effect=rule.effect.value,
                    path_pattern=rule.path_pattern,
                )
                for rule in scope.rules
            ),
        )
    if not isinstance(scope, DiscoveryScope):
        raise ValueError("v2 scope mapping does not support capability scopes")
    return RelationalScope(
        scope_kind="RELATIONAL",
        rules=tuple(
            RelationalScopeRule(
                effect=rule.effect.value,
                schema_pattern=rule.schema_pattern,
                object_pattern=rule.object_pattern,
                object_types=tuple(item.value for item in rule.object_types),
            )
            for rule in scope.rules
        ),
    )
