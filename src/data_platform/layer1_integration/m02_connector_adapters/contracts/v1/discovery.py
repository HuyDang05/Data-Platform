"""M03-owned L1-C05 candidate DTOs produced by M02."""

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.discovery import (
    TechnicalDiscoveryPageV1 as TechnicalDiscoveryPageV1,
)

from .common import AdapterPinV1, StrictContract
from .validation import Availability


class TechnicalItemKind(StrEnum):
    DATABASE = "DATABASE"
    DRIVE = "DRIVE"
    FOLDER = "FOLDER"
    RELATION = "RELATION"
    COLUMN = "COLUMN"
    CONSTRAINT = "CONSTRAINT"
    INDEX = "INDEX"
    COLLECTION = "COLLECTION"
    VIEW = "VIEW"
    OBJECT = "OBJECT"
    FILE = "FILE"
    API_OPERATION = "API_OPERATION"
    API_SCHEMA = "API_SCHEMA"
    MCP_RESOURCE = "MCP_RESOURCE"
    MCP_TOOL = "MCP_TOOL"
    MCP_PROMPT = "MCP_PROMPT"


class TechnicalAttributesV1(StrictContract):
    native_type: str | None = None
    nullable: bool | None = None
    default_expression: str | None = None
    position: int | None = Field(default=None, ge=0)
    validator_status: Availability | None = None
    object_size: int | None = Field(default=None, ge=0)
    etag: str | None = None
    version_id: str | None = None
    modified_at: datetime | None = None
    mime_type: str | None = None
    http_method: Literal["GET", "POST", "HEAD", "PUT", "PATCH", "DELETE"] | None = None
    path_template: str | None = None
    operation_id: str | None = None
    schema_ref: str | None = None
    uri_template: str | None = None
    description: str | None = None


class TechnicalItemV1(StrictContract):
    kind: TechnicalItemKind
    qualified_name: str = Field(min_length=1)
    parent_qualified_name: str | None = None
    attributes: TechnicalAttributesV1


class ProviderCursorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    adapter_pin: AdapterPinV1
    source_id: UUID
    config_version_id: UUID
    run_id: UUID
    cursor_kind: str = Field(min_length=1)
    opaque_value: str = Field(min_length=1)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    expires_at: datetime | None = None


class TechnicalDiscoveryV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    adapter_pin: AdapterPinV1
    source_id: UUID
    config_version_id: UUID
    run_id: UUID
    items: tuple[TechnicalItemV1, ...]
    ordering: Literal["CANONICAL_QUALIFIED_NAME", "PROVIDER_STABLE_TOKEN"]
    next_cursor: ProviderCursorV1 | None

    @model_validator(mode="after")
    def validate_cursor_binding(self) -> "TechnicalDiscoveryV1":
        cursor = self.next_cursor
        if cursor is not None and (
            cursor.adapter_pin != self.adapter_pin
            or cursor.source_id != self.source_id
            or cursor.config_version_id != self.config_version_id
            or cursor.run_id != self.run_id
        ):
            raise ValueError("next cursor belongs to another discovery boundary")
        return self
