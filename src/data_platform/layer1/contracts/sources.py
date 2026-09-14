"""Version 1 source registration and scope HTTP contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CONTRACT_VERSION = "1.0"
API_PRODUCER = "data-platform-api"
_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
_SHA256_PATTERN = r"^[a-f0-9]{64}$"


class StrictLayer1Contract(BaseModel):
    """Immutable closed public contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceConfigurationInput(StrictLayer1Contract):
    schema_version: Literal["1.0"]
    producer: Literal["developer-cli", "contract-test"]
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535, json_schema_extra={"default": 5432})
    database_name: str = Field(min_length=1, max_length=63)
    credential_ref: str = Field(min_length=1, max_length=256)
    ssl_mode: Literal["disable", "prefer", "require"]


class ScopeRuleContract(StrictLayer1Contract):
    model_config = ConfigDict(extra="forbid", frozen=True, title="ScopeRule")

    effect: Literal["ALLOW", "DENY"]
    schema_pattern: str = Field(min_length=1, max_length=128)
    object_pattern: str = Field(min_length=1, max_length=128)
    object_types: tuple[Literal["TABLE", "VIEW"], ...] = Field(
        min_length=1, json_schema_extra={"uniqueItems": True}
    )

    @field_validator("object_types")
    @classmethod
    def object_types_must_be_unique(
        cls, value: tuple[Literal["TABLE", "VIEW"], ...]
    ) -> tuple[Literal["TABLE", "VIEW"], ...]:
        if len(value) != len(set(value)):
            raise ValueError("object_types must be unique")
        return value


class DiscoveryScopeInput(StrictLayer1Contract):
    schema_version: Literal["1.0"]
    producer: Literal["developer-cli", "contract-test"]
    rules: tuple[ScopeRuleContract, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def require_allow_rule(self) -> DiscoveryScopeInput:
        if not any(rule.effect == "ALLOW" for rule in self.rules):
            raise ValueError("scope requires at least one ALLOW rule")
        return self


class SourceCreate(StrictLayer1Contract):
    schema_version: Literal["1.0"]
    producer: Literal["developer-cli", "contract-test"]
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    configuration: SourceConfigurationInput
    scope: DiscoveryScopeInput


class SourceSummary(StrictLayer1Contract):
    schema_version: Literal["1.0"] = "1.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    source_id: UUID
    name: str
    source_type: Literal["POSTGRESQL"]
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


class SourceConfigurationView(StrictLayer1Contract):
    version: int = Field(ge=1)
    host: str
    port: int = Field(ge=1, le=65535)
    database_name: str
    credential_ref: str
    ssl_mode: Literal["disable", "prefer", "require"]


class DiscoveryScopeView(StrictLayer1Contract):
    version: int = Field(ge=1)
    fingerprint: str = Field(pattern=_SHA256_PATTERN)
    rules: tuple[ScopeRuleContract, ...]


class SourceDetail(StrictLayer1Contract):
    source: SourceSummary
    description: str | None
    configuration: SourceConfigurationView
    scope: DiscoveryScopeView
