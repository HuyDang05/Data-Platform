"""Technical observations and canonical metadata value objects."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid5

ASSET_ID_NAMESPACE = UUID("6f5e9d2a-7de2-4a65-bd8b-1e1b19591aa4")
_SHA256 = re.compile(r"^[a-f0-9]{64}$")


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


def _sha256(value: str, field: str) -> str:
    if _SHA256.fullmatch(value) is None:
        raise ValueError(f"{field} must be SHA-256")
    return value


class AssetType(StrEnum):
    TABLE = "TABLE"
    VIEW = "VIEW"


class CanonicalDataType(StrEnum):
    BOOLEAN = "BOOLEAN"
    INTEGER = "INTEGER"
    NUMBER = "NUMBER"
    STRING = "STRING"
    DATE = "DATE"
    TIME = "TIME"
    DATETIME = "DATETIME"
    JSON = "JSON"
    BINARY = "BINARY"
    UUID = "UUID"
    ARRAY = "ARRAY"
    ENUM = "ENUM"
    OTHER = "OTHER"


class RelationshipType(StrEnum):
    FOREIGN_KEY = "FOREIGN_KEY"


class ResolutionStatus(StrEnum):
    RESOLVED = "RESOLVED"
    EXTERNAL = "EXTERNAL"


class ObservationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    NOT_OBSERVED = "NOT_OBSERVED"


class ChangeType(StrEnum):
    FIELD_ADDED = "FIELD_ADDED"
    FIELD_REMOVED = "FIELD_REMOVED"
    FIELD_TYPE_CHANGED = "FIELD_TYPE_CHANGED"
    FIELD_NULLABILITY_CHANGED = "FIELD_NULLABILITY_CHANGED"
    PRIMARY_KEY_CHANGED = "PRIMARY_KEY_CHANGED"
    FOREIGN_KEY_CHANGED = "FOREIGN_KEY_CHANGED"


@dataclass(frozen=True, slots=True, order=True)
class ExternalIdentity:
    database_name: str
    schema_name: str
    object_name: str

    def __post_init__(self) -> None:
        if not all((self.database_name, self.schema_name, self.object_name)):
            raise ValueError("external identity components must not be empty")

    @property
    def canonical(self) -> tuple[str, str, str]:
        return (self.database_name, self.schema_name, self.object_name)


def stable_asset_id(tenant_id: str, source_id: UUID, identity: ExternalIdentity) -> UUID:
    canonical = json.dumps(
        [tenant_id, str(source_id), *identity.canonical],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return uuid5(ASSET_ID_NAMESPACE, canonical)


@dataclass(frozen=True, slots=True)
class DeclaredTypeIdentity:
    schema_name: str
    type_name: str
    category: str | None = None

    def __post_init__(self) -> None:
        if not self.schema_name or not self.type_name:
            raise ValueError("declared type identity components must not be empty")


@dataclass(frozen=True, slots=True)
class TechnicalFieldObservation:
    name: str
    ordinal_position: int
    source_datatype: str
    declared_type_identity: DeclaredTypeIdentity
    nullable: bool
    default_expression: str | None = None
    comment: str | None = None
    primary_key_ordinal: int | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.source_datatype:
            raise ValueError("field name and source datatype must not be empty")
        if self.ordinal_position < 1:
            raise ValueError("field ordinal must be positive")
        if self.primary_key_ordinal is not None and self.primary_key_ordinal < 1:
            raise ValueError("primary-key ordinal must be positive")


@dataclass(frozen=True, slots=True)
class TechnicalRelationshipObservation:
    source_columns: tuple[str, ...]
    target: ExternalIdentity
    target_columns: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.source_columns or len(self.source_columns) != len(self.target_columns):
            raise ValueError("foreign-key columns must be non-empty paired values")


@dataclass(frozen=True, slots=True)
class TechnicalAssetObservation:
    identity: ExternalIdentity
    asset_type: AssetType
    object_comment: str | None
    fields: tuple[TechnicalFieldObservation, ...]
    relationships: tuple[TechnicalRelationshipObservation, ...]


@dataclass(frozen=True, slots=True)
class SchemaField:
    name: str
    ordinal_position: int
    source_datatype: str
    declared_type_identity: DeclaredTypeIdentity
    canonical_datatype: CanonicalDataType
    nullable: bool
    safe_default_expression: str | None = None
    comment: str | None = None
    primary_key_ordinal: int | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.source_datatype:
            raise ValueError("field name and source datatype must not be empty")
        if self.ordinal_position < 1:
            raise ValueError("field ordinal must be positive")
        if self.primary_key_ordinal is not None and self.primary_key_ordinal < 1:
            raise ValueError("primary-key ordinal must be positive")


@dataclass(frozen=True, slots=True)
class AssetRelationship:
    source_columns: tuple[str, ...]
    target: ExternalIdentity
    target_columns: tuple[str, ...]
    resolution_status: ResolutionStatus
    target_asset_id: UUID | None = None
    relationship_type: RelationshipType = RelationshipType.FOREIGN_KEY

    def __post_init__(self) -> None:
        if not self.source_columns or len(self.source_columns) != len(self.target_columns):
            raise ValueError("foreign-key columns must be non-empty paired values")
        if self.resolution_status is ResolutionStatus.RESOLVED and self.target_asset_id is None:
            raise ValueError("resolved relationship requires target asset identity")
        if self.resolution_status is ResolutionStatus.EXTERNAL and self.target_asset_id is not None:
            raise ValueError("external relationship must not claim a target asset")


@dataclass(frozen=True, slots=True)
class CanonicalMetadata:
    asset_type: AssetType
    identity: ExternalIdentity
    object_comment: str | None
    fields: tuple[SchemaField, ...]
    relationships: tuple[AssetRelationship, ...]


@dataclass(frozen=True, slots=True)
class MetadataDiff:
    change_type: ChangeType
    subject: str
    before: object
    after: object

    def __post_init__(self) -> None:
        if not self.subject:
            raise ValueError("metadata diff subject must not be empty")


@dataclass(frozen=True, slots=True)
class MetadataVersion:
    id: UUID
    tenant_id: str
    source_id: UUID
    asset_id: UUID
    version_number: int
    fingerprint: str
    predecessor_version_id: UUID | None
    creating_run_id: UUID
    canonical_metadata: CanonicalMetadata
    structured_diff: tuple[MetadataDiff, ...]
    observed_at: datetime
    created_at: datetime

    def __post_init__(self) -> None:
        if self.version_number < 1:
            raise ValueError("metadata version must be positive")
        _sha256(self.fingerprint, "metadata fingerprint")
        _aware(self.observed_at, "observed_at")
        _aware(self.created_at, "created_at")


@dataclass(frozen=True, slots=True)
class DataAsset:
    id: UUID
    tenant_id: str
    source_id: UUID
    external_identity: ExternalIdentity
    external_identity_fingerprint: str
    display_name: str
    asset_type: AssetType
    observation_status: ObservationStatus
    current_metadata_version_id: UUID
    current_version_number: int
    current_fingerprint: str
    first_seen_at: datetime
    last_observed_at: datetime
    last_observed_run_id: UUID
    row_version: int

    def __post_init__(self) -> None:
        _sha256(self.external_identity_fingerprint, "external identity fingerprint")
        _sha256(self.current_fingerprint, "current fingerprint")
        if self.current_version_number < 1 or self.row_version < 1:
            raise ValueError("asset versions must be positive")
        _aware(self.first_seen_at, "first_seen_at")
        _aware(self.last_observed_at, "last_observed_at")
        if self.last_observed_at < self.first_seen_at:
            raise ValueError("last observation must not precede first observation")
