"""Secret-free operational request consumed by an exact M02 adapter."""

from __future__ import annotations

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.discovery import (
    BoundCursorV1,
)

from .common import AdapterPinV1, StrictContract


class PostgreSQLEndpointV1(StrictContract):
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    database: str = Field(min_length=1, max_length=63)
    tls_mode: Literal["REQUIRE", "VERIFY_FULL", "VERIFY_CA", "DISABLED_LOCAL_ONLY"]

    @field_validator("host", "database")
    @classmethod
    def normalize_identity(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or any(character.isspace() for character in normalized):
            raise ValueError("PostgreSQL endpoint identity is invalid")
        return normalized


class ConnectorOperationV1(StrictContract):
    """One M03-owned operation with a credential reference, never credential material."""

    schema_version: Literal["1.0"] = "1.0"
    operation: Literal["VALIDATE_CONNECTION", "DISCOVER_STRUCTURE"]
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    discovery_run_id: UUID | None = None
    operation_id: UUID
    adapter_pin: AdapterPinV1
    endpoint: PostgreSQLEndpointV1
    credential_ref_id: UUID
    include_schemas: tuple[str, ...] = Field(min_length=1, max_length=100)
    page_size: int = Field(default=1000, ge=1, le=1000)
    page_sequence: int = Field(default=1, ge=1)
    cursor: BoundCursorV1 | None = None
    attempt: int = Field(default=1, ge=1, le=5)

    @field_validator("include_schemas")
    @classmethod
    def schemas_are_unique_and_safe(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(item.strip() for item in value)
        if any(not item or len(item) > 63 for item in normalized):
            raise ValueError("PostgreSQL schema scope is invalid")
        if len(set(normalized)) != len(normalized):
            raise ValueError("PostgreSQL schema scope contains duplicates")
        return normalized

    @model_validator(mode="after")
    def discovery_fields_match_operation(self) -> Self:
        discovery = self.operation == "DISCOVER_STRUCTURE"
        if discovery != (self.discovery_run_id is not None):
            raise ValueError("discovery_run_id is required only for discovery")
        if not discovery and self.cursor is not None:
            raise ValueError("validation cannot carry a discovery cursor")
        return self
