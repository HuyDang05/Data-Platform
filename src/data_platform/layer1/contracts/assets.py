"""Version 1 canonical data asset contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, field_validator, model_validator

from data_platform.layer1.contracts.sources import StrictLayer1Contract

_SHA256_PATTERN = r"^[a-f0-9]{64}$"


class ExternalIdentity(StrictLayer1Contract):
    database_name: str
    schema_name: str
    object_name: str


class DeclaredTypeIdentity(StrictLayer1Contract):
    schema_name: str
    type_name: str
    category: str | None = None


class SchemaField(StrictLayer1Contract):
    name: str
    ordinal_position: int = Field(ge=1)
    source_datatype: str
    declared_type_identity: DeclaredTypeIdentity
    canonical_datatype: Literal[
        "BOOLEAN",
        "INTEGER",
        "NUMBER",
        "STRING",
        "DATE",
        "TIME",
        "DATETIME",
        "JSON",
        "BINARY",
        "UUID",
        "ARRAY",
        "ENUM",
        "OTHER",
    ]
    nullable: bool
    primary_key_ordinal: int | None = Field(default=None, ge=1)
    safe_default_expression: str | None = None
    comment: str | None = None


class AssetRelationship(StrictLayer1Contract):
    relationship_type: Literal["FOREIGN_KEY"] = "FOREIGN_KEY"
    source_columns: tuple[str, ...] = Field(min_length=1)
    target: ExternalIdentity
    target_columns: tuple[str, ...] = Field(min_length=1)
    resolution_status: Literal["RESOLVED", "EXTERNAL"]
    target_asset_id: UUID | None = None

    @model_validator(mode="after")
    def relationship_is_consistent(self) -> AssetRelationship:
        if len(self.source_columns) != len(self.target_columns):
            raise ValueError("foreign-key columns must be paired")
        if self.resolution_status == "RESOLVED" and self.target_asset_id is None:
            raise ValueError("resolved relationship requires target_asset_id")
        if self.resolution_status == "EXTERNAL" and self.target_asset_id is not None:
            raise ValueError("external relationship cannot contain target_asset_id")
        return self


class MetadataDiff(StrictLayer1Contract):
    model_config = ConfigDict(extra="forbid", frozen=True)

    change_type: Literal[
        "FIELD_ADDED",
        "FIELD_REMOVED",
        "FIELD_TYPE_CHANGED",
        "FIELD_NULLABILITY_CHANGED",
        "PRIMARY_KEY_CHANGED",
        "FOREIGN_KEY_CHANGED",
    ]
    subject: str
    before: Any
    after: Any


class MetadataVersion(StrictLayer1Contract):
    version_id: UUID
    version_number: int = Field(ge=1)
    fingerprint: str = Field(pattern=_SHA256_PATTERN)
    creating_run_id: UUID
    observed_at: datetime
    object_comment: str | None = None
    fields: tuple[SchemaField, ...]
    relationships: tuple[AssetRelationship, ...]
    diff: tuple[MetadataDiff, ...]

    @field_validator("observed_at")
    @classmethod
    def observed_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")
        return value.astimezone(UTC)


class AssetSummary(StrictLayer1Contract):
    schema_version: Literal["1.0"] = "1.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    asset_id: UUID
    source_id: UUID
    external_identity: ExternalIdentity
    asset_type: Literal["TABLE", "VIEW"]
    observation_status: Literal["ACTIVE", "NOT_OBSERVED"]
    current_version: int = Field(ge=1)
    fingerprint: str = Field(pattern=_SHA256_PATTERN)
    last_observed_run_id: UUID


class AssetDetail(StrictLayer1Contract):
    asset: AssetSummary
    first_seen_at: datetime
    last_observed_at: datetime
    metadata: MetadataVersion

    @field_validator("first_seen_at", "last_observed_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)
