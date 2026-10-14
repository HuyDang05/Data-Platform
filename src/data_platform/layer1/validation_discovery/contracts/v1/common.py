"""Strict primitives shared by L1-M03 v1 contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceType(StrEnum):
    POSTGRESQL = "POSTGRESQL"
    MONGODB = "MONGODB"
    S3_COMPATIBLE = "S3_COMPATIBLE"
    GOOGLE_DRIVE = "GOOGLE_DRIVE"
    REST_OPENAPI = "REST_OPENAPI"
    MCP_SERVER = "MCP_SERVER"


class AdapterPinV1(StrictContract):
    key: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=64)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")


class SanitizedScopeV1(StrictContract):
    entries: tuple[str, ...] = ()
    namespaces: tuple[str, ...] = ()
    paths: tuple[str, ...] = ()
    resource_patterns: tuple[str, ...] = ()
    operation_ids: tuple[str, ...] = ()


class CanonicalAttributesV1(StrictContract):
    relation_kind: str | None = None
    native_type: str | None = None
    nullable: bool | None = None
    default_expression: str | None = None
    constraint_kind: str | None = None
    column_identities: tuple[str, ...] = ()
    unique: bool | None = None
    index_kind: str | None = None
    referenced_relation_identity: str | None = None
    referenced_column_identities: tuple[str, ...] = ()
    comment_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    options_fingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    validator_schema: dict[str, Any] | None = None
    size: int | None = Field(default=None, ge=0)
    version_id: str | None = None
    etag: str | None = None
    checksum: str | None = None
    mime_type: str | None = None
    modified_at: datetime | None = None
    server: str | None = None
    path_template: str | None = None
    http_method: str | None = None
    operation_id: str | None = None
    schema_: dict[str, Any] | None = Field(default=None, alias="schema")
    security_schemes: tuple[str, ...] = ()
    revision: str | None = None
    capabilities: tuple[str, ...] = ()
    uri_template: str | None = None
    description_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @field_validator("modified_at")
    @classmethod
    def utc_time(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("datetime must be timezone-aware")
        return value.astimezone(UTC)
