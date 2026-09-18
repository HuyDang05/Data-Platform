"""Technical observations and canonical metadata value objects."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid5

import rfc8785

ASSET_ID_NAMESPACE = UUID("6f5e9d2a-7de2-4a65-bd8b-1e1b19591aa4")
ASSET_ISSUE_ID_NAMESPACE = UUID("95a3e43d-8df4-43ce-96bd-c461ec00f002")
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
    PDF_DOCUMENT = "PDF_DOCUMENT"
    API_OPERATION = "API_OPERATION"
    MCP_RESOURCE = "MCP_RESOURCE"
    MCP_TOOL = "MCP_TOOL"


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
    DEPRECATED = "DEPRECATED"


class ChecksumStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class ValidationStatus(StrEnum):
    VALID = "VALID"
    ENCRYPTED = "ENCRYPTED"
    INVALID = "INVALID"
    CORRUPTED = "CORRUPTED"
    UNREADABLE = "UNREADABLE"


class IssueCode(StrEnum):
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    MIME_MISMATCH = "MIME_MISMATCH"
    INVALID_PDF = "INVALID_PDF"
    ENCRYPTED_PDF = "ENCRYPTED_PDF"
    CORRUPTED_PDF = "CORRUPTED_PDF"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    CHECKSUM_UNAVAILABLE = "CHECKSUM_UNAVAILABLE"
    FILE_READ_ERROR = "FILE_READ_ERROR"
    FILE_DISAPPEARED_DURING_SCAN = "FILE_DISAPPEARED_DURING_SCAN"
    OBJECT_CHANGED_DURING_SCAN = "OBJECT_CHANGED_DURING_SCAN"
    DUPLICATE_OPERATION_ID = "DUPLICATE_OPERATION_ID"
    DUPLICATE_CAPABILITY_IDENTITY = "DUPLICATE_CAPABILITY_IDENTITY"
    OPENAPI_REFERENCE_UNRESOLVED = "OPENAPI_REFERENCE_UNRESOLVED"
    OPENAPI_REFERENCE_BLOCKED = "OPENAPI_REFERENCE_BLOCKED"
    OPENAPI_REFERENCE_CIRCULAR = "OPENAPI_REFERENCE_CIRCULAR"
    OPENAPI_REFERENCE_BUDGET_EXCEEDED = "OPENAPI_REFERENCE_BUDGET_EXCEEDED"
    MCP_CAPABILITY_INVALID = "MCP_CAPABILITY_INVALID"
    MCP_LIST_INCOMPLETE = "MCP_LIST_INCOMPLETE"
    TOOL_SAFETY_UNKNOWN = "TOOL_SAFETY_UNKNOWN"
    TOOL_SAFETY_CONFLICT = "TOOL_SAFETY_CONFLICT"


class IssueSeverity(StrEnum):
    WARNING = "WARNING"
    ERROR = "ERROR"


def stable_asset_issue_id(
    tenant_id: str,
    run_id: UUID,
    identity: FileExternalIdentity,
    code: IssueCode,
) -> UUID:
    """Derive an idempotent issue identity for one run/path/classification."""
    canonical = json.dumps(
        [tenant_id, str(run_id), identity.relative_path, code.value],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return uuid5(ASSET_ISSUE_ID_NAMESPACE, canonical)


def stable_capability_issue_id(
    tenant_id: str,
    run_id: UUID,
    subject_kind: str,
    subject_reference: str,
    code: IssueCode,
    document_location: str | None = None,
) -> UUID:
    canonical = json.dumps(
        [tenant_id, str(run_id), subject_kind, subject_reference, document_location, code.value],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return uuid5(ASSET_ISSUE_ID_NAMESPACE, canonical)


class ChangeType(StrEnum):
    FIELD_ADDED = "FIELD_ADDED"
    FIELD_REMOVED = "FIELD_REMOVED"
    FIELD_TYPE_CHANGED = "FIELD_TYPE_CHANGED"
    FIELD_NULLABILITY_CHANGED = "FIELD_NULLABILITY_CHANGED"
    PRIMARY_KEY_CHANGED = "PRIMARY_KEY_CHANGED"
    FOREIGN_KEY_CHANGED = "FOREIGN_KEY_CHANGED"
    CONTENT_CHECKSUM_CHANGED = "CONTENT_CHECKSUM_CHANGED"
    CHECKSUM_STATUS_CHANGED = "CHECKSUM_STATUS_CHANGED"
    SIZE_CHANGED = "SIZE_CHANGED"
    MEDIA_TYPE_CHANGED = "MEDIA_TYPE_CHANGED"
    VALIDATION_STATUS_CHANGED = "VALIDATION_STATUS_CHANGED"
    PDF_VERSION_CHANGED = "PDF_VERSION_CHANGED"
    PAGE_COUNT_CHANGED = "PAGE_COUNT_CHANGED"
    ENCRYPTION_STATUS_CHANGED = "ENCRYPTION_STATUS_CHANGED"
    DOCUMENT_METADATA_CHANGED = "DOCUMENT_METADATA_CHANGED"
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    TYPE_CHANGED = "TYPE_CHANGED"
    SCHEMA_CHANGED = "SCHEMA_CHANGED"
    SECURITY_CHANGED = "SECURITY_CHANGED"
    POLICY_CHANGED = "POLICY_CHANGED"
    METADATA_CHANGED = "METADATA_CHANGED"


class McpResourceKind(StrEnum):
    RESOURCE = "RESOURCE"
    TEMPLATE = "TEMPLATE"


class ToolRiskClassification(StrEnum):
    READ_ONLY_CANDIDATE = "READ_ONLY_CANDIDATE"
    SIDE_EFFECTING = "SIDE_EFFECTING"
    UNKNOWN = "UNKNOWN"


class ToolExecutionPolicy(StrEnum):
    DENY_AUTO_INVOKE = "DENY_AUTO_INVOKE"
    READ_ONLY_ALLOWED = "READ_ONLY_ALLOWED"
    HUMAN_APPROVAL_REQUIRED = "HUMAN_APPROVAL_REQUIRED"


@dataclass(frozen=True, slots=True)
class F003Fingerprint:
    algorithm: str
    value: str

    def __post_init__(self) -> None:
        if self.algorithm != "sha256-jcs-f003-v1":
            raise ValueError("unsupported F003 fingerprint algorithm")
        _sha256(self.value, "fingerprint")


def canonical_f003_fingerprint(value: Mapping[str, object]) -> F003Fingerprint:
    """Hash an RFC 8785 semantic projection without changing legacy serializers."""
    encoded = rfc8785.dumps(dict(value))
    return F003Fingerprint("sha256-jcs-f003-v1", hashlib.sha256(encoded).hexdigest())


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


@dataclass(frozen=True, slots=True, order=True)
class FileExternalIdentity:
    relative_path: str

    def __post_init__(self) -> None:
        encoded = self.relative_path.encode("utf-8")
        if (
            not self.relative_path
            or len(encoded) > 1024
            or self.relative_path.startswith(("/", "\\"))
            or self.relative_path.endswith("/")
            or "\x00" in self.relative_path
            or "//" in self.relative_path
            or any(segment in {".", ".."} for segment in self.relative_path.split("/"))
        ):
            raise ValueError("file identity must be an exact canonical relative path")

    @property
    def canonical(self) -> tuple[str, str]:
        return ("FILE", self.relative_path)


@dataclass(frozen=True, slots=True, order=True)
class ApiOperationIdentity:
    method: str
    path: str

    def __post_init__(self) -> None:
        if self.method != self.method.upper() or not self.method.isalpha():
            raise ValueError("API operation method must be uppercase")
        if not self.path.startswith("/") or len(self.path) > 2048:
            raise ValueError("API operation path must be an absolute path template")

    @property
    def canonical(self) -> tuple[str, str, str]:
        return ("API_OPERATION", self.method, self.path)


@dataclass(frozen=True, slots=True, order=True)
class McpResourceIdentity:
    resource_kind: McpResourceKind
    uri: str

    def __post_init__(self) -> None:
        if not self.uri or len(self.uri) > 4096:
            raise ValueError("MCP resource URI must contain 1-4096 characters")

    @property
    def canonical(self) -> tuple[str, str, str]:
        return ("MCP_RESOURCE", self.resource_kind.value, self.uri)


@dataclass(frozen=True, slots=True, order=True)
class McpToolIdentity:
    canonical_name: str

    def __post_init__(self) -> None:
        if (
            self.canonical_name != self.canonical_name.strip()
            or not 1 <= len(self.canonical_name) <= 128
        ):
            raise ValueError("MCP tool name must be canonical and contain 1-128 characters")

    @property
    def canonical(self) -> tuple[str, str]:
        return ("MCP_TOOL", self.canonical_name)


ExternalIdentityLike = (
    ExternalIdentity
    | FileExternalIdentity
    | ApiOperationIdentity
    | McpResourceIdentity
    | McpToolIdentity
)


def stable_asset_id(tenant_id: str, source_id: UUID, identity: ExternalIdentityLike) -> UUID:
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
class Checksum:
    status: ChecksumStatus
    algorithm: str | None
    value: str | None

    def __post_init__(self) -> None:
        if self.status is ChecksumStatus.AVAILABLE:
            if self.algorithm != "SHA-256" or self.value is None:
                raise ValueError("available checksum requires SHA-256 algorithm and value")
            _sha256(self.value, "checksum")
        elif self.algorithm is not None or self.value is not None:
            raise ValueError("unavailable checksum cannot contain algorithm or value")


@dataclass(frozen=True, slots=True)
class PdfProperties:
    format_version: str | None
    page_count: int | None
    encrypted: bool
    corrupted: bool
    title: str | None = None
    author: str | None = None

    def __post_init__(self) -> None:
        if self.page_count is not None and self.page_count < 0:
            raise ValueError("PDF page count must not be negative")
        if self.title is not None and len(self.title) > 1024:
            raise ValueError("PDF title must not exceed 1024 characters")
        if self.author is not None and len(self.author) > 1024:
            raise ValueError("PDF author must not exceed 1024 characters")


@dataclass(frozen=True, slots=True)
class FileSourceProperties:
    last_modified: datetime | None = None
    etag: str | None = None
    storage_version_id: str | None = None

    def __post_init__(self) -> None:
        if self.last_modified is not None:
            _aware(self.last_modified, "last_modified")


@dataclass(frozen=True, slots=True)
class FileTechnicalObservation:
    identity: FileExternalIdentity
    display_name: str
    extension: str | None
    size_bytes: int
    declared_media_type: str | None
    detected_media_type: str | None
    checksum: Checksum
    validation_status: ValidationStatus
    pdf: PdfProperties
    source_properties: FileSourceProperties

    def __post_init__(self) -> None:
        if not self.display_name or len(self.display_name) > 1024:
            raise ValueError("file display name must contain 1-1024 characters")
        if self.size_bytes < 0:
            raise ValueError("file size must not be negative")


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
class CanonicalFileMetadata:
    identity: FileExternalIdentity
    display_name: str
    extension: str | None
    size_bytes: int
    declared_media_type: str | None
    detected_media_type: str | None
    checksum: Checksum
    validation_status: ValidationStatus
    pdf: PdfProperties
    source_properties: FileSourceProperties

    @property
    def asset_type(self) -> AssetType:
        return AssetType.PDF_DOCUMENT

    def __post_init__(self) -> None:
        if not self.display_name or len(self.display_name) > 1024:
            raise ValueError("file display name must contain 1-1024 characters")
        if self.size_bytes < 0:
            raise ValueError("file size must not be negative")


CanonicalMetadataLike = CanonicalMetadata | CanonicalFileMetadata


@dataclass(frozen=True, slots=True)
class CanonicalCapabilityMetadata:
    asset_type: AssetType
    identity: ApiOperationIdentity | McpResourceIdentity | McpToolIdentity
    display_name: str
    metadata: dict[str, object]
    provenance: dict[str, object]

    def __post_init__(self) -> None:
        expected = {
            ApiOperationIdentity: AssetType.API_OPERATION,
            McpResourceIdentity: AssetType.MCP_RESOURCE,
            McpToolIdentity: AssetType.MCP_TOOL,
        }
        if expected[type(self.identity)] is not self.asset_type:
            raise ValueError("capability identity and asset type disagree")
        if not 1 <= len(self.display_name) <= 1024:
            raise ValueError("capability display name must contain 1-1024 characters")


CanonicalMetadataLike = CanonicalMetadata | CanonicalFileMetadata | CanonicalCapabilityMetadata


@dataclass(frozen=True, slots=True)
class CanonicalAssetCandidate:
    """One normalized asset ready for an atomic catalog publication."""

    asset_id: UUID
    tenant_id: str
    source_id: UUID
    external_identity_fingerprint: str
    fingerprint: str
    metadata: CanonicalMetadata

    def __post_init__(self) -> None:
        if self.asset_id != stable_asset_id(self.tenant_id, self.source_id, self.metadata.identity):
            raise ValueError("candidate asset identity is not stable")
        _sha256(self.external_identity_fingerprint, "external identity fingerprint")
        _sha256(self.fingerprint, "metadata fingerprint")


@dataclass(frozen=True, slots=True)
class CanonicalFileAssetCandidate:
    asset_id: UUID
    tenant_id: str
    source_id: UUID
    external_identity_fingerprint: str
    fingerprint: str
    metadata: CanonicalFileMetadata

    def __post_init__(self) -> None:
        if self.asset_id != stable_asset_id(self.tenant_id, self.source_id, self.metadata.identity):
            raise ValueError("candidate asset identity is not stable")
        _sha256(self.external_identity_fingerprint, "external identity fingerprint")
        _sha256(self.fingerprint, "metadata fingerprint")


@dataclass(frozen=True, slots=True)
class CanonicalCapabilityAssetCandidate:
    asset_id: UUID
    tenant_id: str
    source_id: UUID
    external_identity_fingerprint: str
    fingerprint: str
    metadata: CanonicalCapabilityMetadata
    fingerprint_algorithm: str = "sha256-jcs-f003-v1"

    def __post_init__(self) -> None:
        if self.asset_id != stable_asset_id(self.tenant_id, self.source_id, self.metadata.identity):
            raise ValueError("candidate asset identity is not stable")
        _sha256(self.external_identity_fingerprint, "external identity fingerprint")
        _sha256(self.fingerprint, "metadata fingerprint")
        if self.fingerprint_algorithm != "sha256-jcs-f003-v1":
            raise ValueError("capability candidate fingerprint algorithm is invalid")


CanonicalAssetCandidateLike = (
    CanonicalAssetCandidate | CanonicalFileAssetCandidate | CanonicalCapabilityAssetCandidate
)


def _json_sha256(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def external_identity_fingerprint(identity: ExternalIdentityLike) -> str:
    """Hash an exact external identity independently from its asset metadata."""
    return _json_sha256(identity.canonical)


def canonical_data_type(field: TechnicalFieldObservation) -> CanonicalDataType:
    """Map PostgreSQL declared types to the intentionally small canonical family."""
    name = field.declared_type_identity.type_name.casefold()
    category = (field.declared_type_identity.category or "").upper()
    rendered = field.source_datatype.casefold()
    if category == "A" or rendered.endswith("[]") or name.startswith("_"):
        return CanonicalDataType.ARRAY
    if category == "E":
        return CanonicalDataType.ENUM
    if name in {"bool", "boolean"}:
        return CanonicalDataType.BOOLEAN
    if name in {"int2", "int4", "int8", "smallint", "integer", "bigint"}:
        return CanonicalDataType.INTEGER
    if category == "N" or name in {"numeric", "decimal", "float4", "float8", "money"}:
        return CanonicalDataType.NUMBER
    if name in {"json", "jsonb"}:
        return CanonicalDataType.JSON
    if name == "bytea":
        return CanonicalDataType.BINARY
    if name == "uuid":
        return CanonicalDataType.UUID
    if name == "date":
        return CanonicalDataType.DATE
    if name in {"time", "timetz"}:
        return CanonicalDataType.TIME
    if category == "D" or name in {"timestamp", "timestamptz", "interval"}:
        return CanonicalDataType.DATETIME
    if category == "S" or name in {"text", "varchar", "bpchar", "char", "name"}:
        return CanonicalDataType.STRING
    return CanonicalDataType.OTHER


def _metadata_core(metadata: CanonicalMetadata) -> dict[str, object]:
    return {
        "asset_type": metadata.asset_type.value,
        "identity": metadata.identity.canonical,
        "fields": [
            {
                "name": field.name,
                "ordinal_position": field.ordinal_position,
                "source_datatype": field.source_datatype,
                "declared_type": (
                    field.declared_type_identity.schema_name,
                    field.declared_type_identity.type_name,
                    field.declared_type_identity.category,
                ),
                "canonical_datatype": field.canonical_datatype.value,
                "nullable": field.nullable,
                "primary_key_ordinal": field.primary_key_ordinal,
            }
            for field in metadata.fields
        ],
        "relationships": [
            {
                "source_columns": relationship.source_columns,
                "target": relationship.target.canonical,
                "target_columns": relationship.target_columns,
                "resolution_status": relationship.resolution_status.value,
            }
            for relationship in metadata.relationships
        ],
    }


def canonicalize_observations(
    tenant_id: str,
    source_id: UUID,
    observations: tuple[TechnicalAssetObservation, ...] | list[TechnicalAssetObservation],
) -> tuple[CanonicalAssetCandidate, ...]:
    """Normalize unordered PostgreSQL observations into stable canonical candidates."""
    if not tenant_id:
        raise ValueError("tenant identity must not be empty")
    by_identity: dict[ExternalIdentity, TechnicalAssetObservation] = {}
    for observation in observations:
        if observation.identity in by_identity:
            raise ValueError("duplicate technical asset observation")
        by_identity[observation.identity] = observation
    asset_ids = {
        identity: stable_asset_id(tenant_id, source_id, identity) for identity in by_identity
    }
    candidates: list[CanonicalAssetCandidate] = []
    for identity in sorted(by_identity):
        observation = by_identity[identity]
        fields = sorted(observation.fields, key=lambda item: item.ordinal_position)
        if len({field.name for field in fields}) != len(fields) or len(
            {field.ordinal_position for field in fields}
        ) != len(fields):
            raise ValueError("technical fields must have unique names and ordinals")
        canonical_fields = tuple(
            SchemaField(
                name=field.name,
                ordinal_position=field.ordinal_position,
                source_datatype=field.source_datatype,
                declared_type_identity=field.declared_type_identity,
                canonical_datatype=canonical_data_type(field),
                nullable=field.nullable,
                safe_default_expression=field.default_expression,
                comment=field.comment,
                primary_key_ordinal=field.primary_key_ordinal,
            )
            for field in fields
        )
        relationships = tuple(
            sorted(
                (
                    AssetRelationship(
                        source_columns=relationship.source_columns,
                        target=relationship.target,
                        target_columns=relationship.target_columns,
                        resolution_status=(
                            ResolutionStatus.RESOLVED
                            if relationship.target in asset_ids
                            else ResolutionStatus.EXTERNAL
                        ),
                        target_asset_id=asset_ids.get(relationship.target),
                    )
                    for relationship in observation.relationships
                ),
                key=lambda item: (
                    item.source_columns,
                    item.target.canonical,
                    item.target_columns,
                ),
            )
        )
        metadata = CanonicalMetadata(
            asset_type=observation.asset_type,
            identity=identity,
            object_comment=observation.object_comment,
            fields=canonical_fields,
            relationships=relationships,
        )
        candidates.append(
            CanonicalAssetCandidate(
                asset_id=asset_ids[identity],
                tenant_id=tenant_id,
                source_id=source_id,
                external_identity_fingerprint=external_identity_fingerprint(identity),
                fingerprint=_json_sha256(_metadata_core(metadata)),
                metadata=metadata,
            )
        )
    return tuple(candidates)


def _file_metadata_core(metadata: CanonicalFileMetadata) -> dict[str, object]:
    """Return only semantic file fields; volatile storage hints are provenance, not content."""
    return {
        "size_bytes": metadata.size_bytes,
        "declared_media_type": metadata.declared_media_type,
        "detected_media_type": metadata.detected_media_type,
        "checksum": {
            "status": metadata.checksum.status.value,
            "algorithm": metadata.checksum.algorithm,
            "value": metadata.checksum.value,
        },
        "validation_status": metadata.validation_status.value,
        "pdf": {
            "format_version": metadata.pdf.format_version,
            "page_count": metadata.pdf.page_count,
            "encrypted": metadata.pdf.encrypted,
            "corrupted": metadata.pdf.corrupted,
            "title": metadata.pdf.title,
            "author": metadata.pdf.author,
        },
    }


def canonicalize_file_observations(
    tenant_id: str,
    source_id: UUID,
    observations: tuple[FileTechnicalObservation, ...] | list[FileTechnicalObservation],
) -> tuple[CanonicalFileAssetCandidate, ...]:
    """Normalize exact file identities into deterministic PDF catalog candidates."""
    if not tenant_id:
        raise ValueError("tenant identity must not be empty")
    by_identity: dict[FileExternalIdentity, FileTechnicalObservation] = {}
    for observation in observations:
        if observation.identity in by_identity:
            raise ValueError("duplicate file technical observation")
        by_identity[observation.identity] = observation
    candidates: list[CanonicalFileAssetCandidate] = []
    for identity in sorted(by_identity):
        observation = by_identity[identity]
        metadata = CanonicalFileMetadata(
            identity=identity,
            display_name=observation.display_name,
            extension=observation.extension,
            size_bytes=observation.size_bytes,
            declared_media_type=observation.declared_media_type,
            detected_media_type=observation.detected_media_type,
            checksum=observation.checksum,
            validation_status=observation.validation_status,
            pdf=observation.pdf,
            source_properties=observation.source_properties,
        )
        candidates.append(
            CanonicalFileAssetCandidate(
                asset_id=stable_asset_id(tenant_id, source_id, identity),
                tenant_id=tenant_id,
                source_id=source_id,
                external_identity_fingerprint=external_identity_fingerprint(identity),
                fingerprint=_json_sha256(_file_metadata_core(metadata)),
                metadata=metadata,
            )
        )
    return tuple(candidates)


def canonicalize_capability_metadata(
    tenant_id: str,
    source_id: UUID,
    metadata: CanonicalCapabilityMetadata,
) -> CanonicalCapabilityAssetCandidate:
    """Create a stable F003 candidate from already-normalized capability metadata."""
    if not tenant_id:
        raise ValueError("tenant identity must not be empty")
    from data_platform.layer1.domain.tool_policy import apply_mcp_tool_policy

    stamped = apply_mcp_tool_policy(metadata)
    if not isinstance(stamped, CanonicalCapabilityMetadata):
        raise ValueError("capability metadata normalization failed")
    metadata = stamped
    semantic = _semantic_capability_payload(metadata.metadata)
    fingerprint_core: dict[str, object] = {
        "asset_type": metadata.asset_type.value,
        "identity": metadata.identity.canonical,
        "display_name": metadata.display_name,
        "metadata": semantic,
    }
    if metadata.asset_type is AssetType.MCP_TOOL:
        fingerprint_core["tool_risk"] = semantic.get("tool_risk")
        fingerprint_core["execution_policy"] = semantic.get("execution_policy")
        fingerprint_core["policy_version"] = semantic.get("policy_version")
    fingerprint = canonical_f003_fingerprint(fingerprint_core)
    return CanonicalCapabilityAssetCandidate(
        asset_id=stable_asset_id(tenant_id, source_id, metadata.identity),
        tenant_id=tenant_id,
        source_id=source_id,
        external_identity_fingerprint=external_identity_fingerprint(metadata.identity),
        fingerprint=fingerprint.value,
        metadata=metadata,
        fingerprint_algorithm=fingerprint.algorithm,
    )


def _semantic_capability_payload(payload: Mapping[str, object]) -> dict[str, object]:
    """Drop run/time/cursor/checksum fields that must not version an identity."""

    volatile = {"cursor", "ordinal", "list_position", "observed_at", "raw_snapshot_ref"}
    projected: dict[str, object] = {}
    for key, value in payload.items():
        if key in volatile:
            continue
        if key == "specification" and isinstance(value, Mapping):
            projected[key] = {
                inner_key: inner_value
                for inner_key, inner_value in value.items()
                if inner_key != "document_checksum"
            }
            continue
        projected[key] = value
    return projected


def _diff_value(before: object, after: object) -> tuple[object, object]:
    return copy.deepcopy(before), copy.deepcopy(after)


def _map_named(items: object, key: str) -> dict[str, Mapping[str, object]]:
    if not isinstance(items, list):
        return {}
    mapped: dict[str, Mapping[str, object]] = {}
    for item in items:
        if isinstance(item, Mapping) and item.get(key) is not None:
            mapped[str(item[key])] = item
    return mapped


def _append_mapping_diffs(
    changes: list[MetadataDiff],
    *,
    before_items: object,
    after_items: object,
    key: str,
    subject_prefix: str,
    change_type: ChangeType,
    schema_suffix: str | None = None,
) -> None:
    before_map = _map_named(before_items, key)
    after_map = _map_named(after_items, key)
    for name in sorted(set(before_map) | set(after_map)):
        previous = before_map.get(name)
        current = after_map.get(name)
        if previous == current:
            continue
        subject = f"{subject_prefix}:{name}"
        if (
            schema_suffix is not None
            and previous is not None
            and current is not None
            and previous.get(schema_suffix) != current.get(schema_suffix)
        ):
            subject = f"{subject}/schema"
        left, right = _diff_value(previous, current)
        changes.append(MetadataDiff(change_type, subject, left, right))


def diff_canonical_capability_metadata(
    before: CanonicalCapabilityMetadata,
    after: CanonicalCapabilityMetadata,
) -> tuple[MetadataDiff, ...]:
    """Compare two capability envelopes without using the legacy serializers."""
    if before.identity != after.identity:
        raise ValueError("capability metadata identities must match")
    changes: list[MetadataDiff] = []
    if before.asset_type is not after.asset_type:
        changes.append(
            MetadataDiff(
                ChangeType.TYPE_CHANGED,
                "asset_type",
                before.asset_type.value,
                after.asset_type.value,
            )
        )
        return tuple(changes)
    if before.display_name != after.display_name:
        changes.append(
            MetadataDiff(
                ChangeType.METADATA_CHANGED,
                "display_name",
                before.display_name,
                after.display_name,
            )
        )
    before_payload = _semantic_capability_payload(before.metadata)
    after_payload = _semantic_capability_payload(after.metadata)
    if before.asset_type is AssetType.API_OPERATION:
        _append_mapping_diffs(
            changes,
            before_items=before_payload.get("parameters"),
            after_items=after_payload.get("parameters"),
            key="name",
            subject_prefix="parameter",
            change_type=ChangeType.SCHEMA_CHANGED,
            schema_suffix="schema_type",
        )
        _append_mapping_diffs(
            changes,
            before_items=before_payload.get("request_bodies"),
            after_items=after_payload.get("request_bodies"),
            key="content_type",
            subject_prefix="request_bodies",
            change_type=ChangeType.SCHEMA_CHANGED,
            schema_suffix="schema",
        )
        _append_mapping_diffs(
            changes,
            before_items=before_payload.get("responses"),
            after_items=after_payload.get("responses"),
            key="status",
            subject_prefix="responses",
            change_type=ChangeType.SCHEMA_CHANGED,
            schema_suffix="schema",
        )
        if before_payload.get("security_requirements") != after_payload.get(
            "security_requirements"
        ):
            left, right = _diff_value(
                before_payload.get("security_requirements"),
                after_payload.get("security_requirements"),
            )
            changes.append(
                MetadataDiff(ChangeType.SECURITY_CHANGED, "security_requirements", left, right)
            )
        for field in ("deprecated", "summary", "tags", "operation_id", "callbacks"):
            if before_payload.get(field) != after_payload.get(field):
                left, right = _diff_value(before_payload.get(field), after_payload.get(field))
                changes.append(MetadataDiff(ChangeType.METADATA_CHANGED, field, left, right))
    elif before.asset_type is AssetType.MCP_TOOL:
        if before_payload.get("input_schema") != after_payload.get("input_schema"):
            left, right = _diff_value(
                before_payload.get("input_schema"), after_payload.get("input_schema")
            )
            changes.append(
                MetadataDiff(ChangeType.SCHEMA_CHANGED, "tool.input_schema", left, right)
            )
        if before_payload.get("output_schema") != after_payload.get("output_schema"):
            left, right = _diff_value(
                before_payload.get("output_schema"), after_payload.get("output_schema")
            )
            changes.append(
                MetadataDiff(ChangeType.SCHEMA_CHANGED, "tool.output_schema", left, right)
            )
        before_policy = {
            "tool_risk": before_payload.get("tool_risk"),
            "execution_policy": before_payload.get("execution_policy"),
            "policy_version": before_payload.get("policy_version"),
        }
        after_policy = {
            "tool_risk": after_payload.get("tool_risk"),
            "execution_policy": after_payload.get("execution_policy"),
            "policy_version": after_payload.get("policy_version"),
        }
        if before_policy != after_policy:
            left, right = _diff_value(before_policy, after_policy)
            changes.append(
                MetadataDiff(ChangeType.POLICY_CHANGED, "tool.execution_policy", left, right)
            )
        for field in ("title", "description", "annotations"):
            if before_payload.get(field) != after_payload.get(field):
                left, right = _diff_value(before_payload.get(field), after_payload.get(field))
                changes.append(
                    MetadataDiff(ChangeType.METADATA_CHANGED, f"tool.{field}", left, right)
                )
    else:
        if before_payload.get("mime_type") != after_payload.get("mime_type"):
            left, right = _diff_value(
                before_payload.get("mime_type"), after_payload.get("mime_type")
            )
            changes.append(
                MetadataDiff(ChangeType.METADATA_CHANGED, "resource.mime_type", left, right)
            )
        for field in ("name", "title", "description", "annotations", "size"):
            if before_payload.get(field) != after_payload.get(field):
                left, right = _diff_value(before_payload.get(field), after_payload.get(field))
                changes.append(
                    MetadataDiff(ChangeType.METADATA_CHANGED, f"resource.{field}", left, right)
                )
    handled = {
        "parameters",
        "request_bodies",
        "responses",
        "security_requirements",
        "deprecated",
        "summary",
        "tags",
        "operation_id",
        "callbacks",
        "input_schema",
        "output_schema",
        "tool_risk",
        "execution_policy",
        "policy_version",
        "policy_reasons",
        "title",
        "description",
        "annotations",
        "mime_type",
        "name",
        "size",
        "specification",
        "service",
    }
    leftover_keys = sorted(
        key
        for key in set(before_payload) | set(after_payload)
        if key not in handled and before_payload.get(key) != after_payload.get(key)
    )
    for key in leftover_keys:
        left, right = _diff_value(before_payload.get(key), after_payload.get(key))
        changes.append(MetadataDiff(ChangeType.METADATA_CHANGED, key, left, right))
    return tuple(changes)


@dataclass(frozen=True, slots=True)
class MetadataDiff:
    change_type: ChangeType
    subject: str
    before: object
    after: object

    def __post_init__(self) -> None:
        if not self.subject:
            raise ValueError("metadata diff subject must not be empty")


def _declared_type_value(value: DeclaredTypeIdentity) -> dict[str, str | None]:
    return {
        "schema_name": value.schema_name,
        "type_name": value.type_name,
        "category": value.category,
    }


def _field_value(field: SchemaField) -> dict[str, object]:
    """Return the closed, fingerprint-relevant value for add/remove evidence."""
    return {
        "name": field.name,
        "ordinal_position": field.ordinal_position,
        "source_datatype": field.source_datatype,
        "declared_type_identity": _declared_type_value(field.declared_type_identity),
        "canonical_datatype": field.canonical_datatype.value,
        "nullable": field.nullable,
        "primary_key_ordinal": field.primary_key_ordinal,
    }


def _field_type_value(field: SchemaField) -> dict[str, object]:
    return {
        "ordinal_position": field.ordinal_position,
        "source_datatype": field.source_datatype,
        "declared_type_identity": _declared_type_value(field.declared_type_identity),
        "canonical_datatype": field.canonical_datatype.value,
    }


def _primary_key_value(metadata: CanonicalMetadata) -> list[str]:
    keyed = (field for field in metadata.fields if field.primary_key_ordinal is not None)
    return [
        field.name
        for field in sorted(
            keyed,
            key=lambda item: (item.primary_key_ordinal or 0, item.name),
        )
    ]


def _foreign_key_value(metadata: CanonicalMetadata) -> list[dict[str, object]]:
    return [
        {
            "relationship_type": relationship.relationship_type.value,
            "source_columns": list(relationship.source_columns),
            "target": {
                "database_name": relationship.target.database_name,
                "schema_name": relationship.target.schema_name,
                "object_name": relationship.target.object_name,
            },
            "target_columns": list(relationship.target_columns),
            "resolution_status": relationship.resolution_status.value,
        }
        for relationship in metadata.relationships
    ]


def diff_canonical_metadata(
    before: CanonicalMetadata,
    after: CanonicalMetadata,
) -> tuple[MetadataDiff, ...]:
    """Generate a deterministic structured diff between adjacent asset versions."""
    if before.identity != after.identity:
        raise ValueError("metadata diff requires the same external identity")

    changes: list[MetadataDiff] = []
    if before.asset_type is not after.asset_type:
        changes.append(
            MetadataDiff(
                change_type=ChangeType.FIELD_TYPE_CHANGED,
                subject="asset_type",
                before=before.asset_type.value,
                after=after.asset_type.value,
            )
        )

    before_fields = {field.name: field for field in before.fields}
    after_fields = {field.name: field for field in after.fields}
    for name in sorted(before_fields.keys() - after_fields):
        changes.append(
            MetadataDiff(
                change_type=ChangeType.FIELD_REMOVED,
                subject=f"field:{name}",
                before=_field_value(before_fields[name]),
                after=None,
            )
        )
    for name in sorted(after_fields.keys() - before_fields):
        changes.append(
            MetadataDiff(
                change_type=ChangeType.FIELD_ADDED,
                subject=f"field:{name}",
                before=None,
                after=_field_value(after_fields[name]),
            )
        )
    for name in sorted(before_fields.keys() & after_fields):
        old_field = before_fields[name]
        new_field = after_fields[name]
        old_type = _field_type_value(old_field)
        new_type = _field_type_value(new_field)
        if old_type != new_type:
            changes.append(
                MetadataDiff(
                    change_type=ChangeType.FIELD_TYPE_CHANGED,
                    subject=f"field:{name}",
                    before=old_type,
                    after=new_type,
                )
            )
        if old_field.nullable != new_field.nullable:
            changes.append(
                MetadataDiff(
                    change_type=ChangeType.FIELD_NULLABILITY_CHANGED,
                    subject=f"field:{name}",
                    before=old_field.nullable,
                    after=new_field.nullable,
                )
            )

    old_primary_key = _primary_key_value(before)
    new_primary_key = _primary_key_value(after)
    if old_primary_key != new_primary_key:
        changes.append(
            MetadataDiff(
                change_type=ChangeType.PRIMARY_KEY_CHANGED,
                subject="primary_key",
                before=old_primary_key,
                after=new_primary_key,
            )
        )

    old_foreign_keys = _foreign_key_value(before)
    new_foreign_keys = _foreign_key_value(after)
    if old_foreign_keys != new_foreign_keys:
        changes.append(
            MetadataDiff(
                change_type=ChangeType.FOREIGN_KEY_CHANGED,
                subject="foreign_keys",
                before=old_foreign_keys,
                after=new_foreign_keys,
            )
        )
    return tuple(changes)


def diff_canonical_file_metadata(
    before: CanonicalFileMetadata,
    after: CanonicalFileMetadata,
) -> tuple[MetadataDiff, ...]:
    """Generate the closed, deterministic diff between adjacent PDF versions."""
    if before.identity != after.identity:
        raise ValueError("metadata diff requires the same external identity")

    changes: list[MetadataDiff] = []

    before_checksum = {
        "algorithm": before.checksum.algorithm,
        "value": before.checksum.value,
    }
    after_checksum = {
        "algorithm": after.checksum.algorithm,
        "value": after.checksum.value,
    }
    if before_checksum != after_checksum:
        changes.append(
            MetadataDiff(
                ChangeType.CONTENT_CHECKSUM_CHANGED,
                "checksum",
                before_checksum,
                after_checksum,
            )
        )
    if before.checksum.status is not after.checksum.status:
        changes.append(
            MetadataDiff(
                ChangeType.CHECKSUM_STATUS_CHANGED,
                "checksum.status",
                before.checksum.status.value,
                after.checksum.status.value,
            )
        )
    if before.size_bytes != after.size_bytes:
        changes.append(
            MetadataDiff(
                ChangeType.SIZE_CHANGED,
                "size_bytes",
                before.size_bytes,
                after.size_bytes,
            )
        )
    before_media = {
        "declared": before.declared_media_type,
        "detected": before.detected_media_type,
    }
    after_media = {
        "declared": after.declared_media_type,
        "detected": after.detected_media_type,
    }
    if before_media != after_media:
        changes.append(
            MetadataDiff(
                ChangeType.MEDIA_TYPE_CHANGED,
                "media_type",
                before_media,
                after_media,
            )
        )
    before_validation = {
        "status": before.validation_status.value,
        "corrupted": before.pdf.corrupted,
    }
    after_validation = {
        "status": after.validation_status.value,
        "corrupted": after.pdf.corrupted,
    }
    if before_validation != after_validation:
        changes.append(
            MetadataDiff(
                ChangeType.VALIDATION_STATUS_CHANGED,
                "validation",
                before_validation,
                after_validation,
            )
        )
    if before.pdf.format_version != after.pdf.format_version:
        changes.append(
            MetadataDiff(
                ChangeType.PDF_VERSION_CHANGED,
                "pdf.format_version",
                before.pdf.format_version,
                after.pdf.format_version,
            )
        )
    if before.pdf.page_count != after.pdf.page_count:
        changes.append(
            MetadataDiff(
                ChangeType.PAGE_COUNT_CHANGED,
                "pdf.page_count",
                before.pdf.page_count,
                after.pdf.page_count,
            )
        )
    if before.pdf.encrypted != after.pdf.encrypted:
        changes.append(
            MetadataDiff(
                ChangeType.ENCRYPTION_STATUS_CHANGED,
                "pdf.encrypted",
                before.pdf.encrypted,
                after.pdf.encrypted,
            )
        )
    before_document = {"title": before.pdf.title, "author": before.pdf.author}
    after_document = {"title": after.pdf.title, "author": after.pdf.author}
    if before_document != after_document:
        changes.append(
            MetadataDiff(
                ChangeType.DOCUMENT_METADATA_CHANGED,
                "pdf.document_metadata",
                before_document,
                after_document,
            )
        )
    return tuple(changes)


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
    canonical_metadata: CanonicalMetadataLike
    structured_diff: tuple[MetadataDiff, ...]
    observed_at: datetime
    created_at: datetime
    fingerprint_algorithm: str = "legacy-layer1"

    def __post_init__(self) -> None:
        if self.version_number < 1:
            raise ValueError("metadata version must be positive")
        _sha256(self.fingerprint, "metadata fingerprint")
        _aware(self.observed_at, "observed_at")
        _aware(self.created_at, "created_at")
        if self.fingerprint_algorithm not in {"legacy-layer1", "sha256-jcs-f003-v1"}:
            raise ValueError("metadata fingerprint algorithm is unsupported")


@dataclass(frozen=True, slots=True)
class DataAsset:
    id: UUID
    tenant_id: str
    source_id: UUID
    external_identity: ExternalIdentityLike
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
    current_validation_status: ValidationStatus | None = None
    observation_status_run_id: UUID | None = None
    observation_status_changed_at: datetime | None = None
    consecutive_missing_count: int = 0
    current_tool_risk: ToolRiskClassification | None = None
    current_execution_policy: ToolExecutionPolicy | None = None

    def __post_init__(self) -> None:
        _sha256(self.external_identity_fingerprint, "external identity fingerprint")
        _sha256(self.current_fingerprint, "current fingerprint")
        if self.current_version_number < 1 or self.row_version < 1:
            raise ValueError("asset versions must be positive")
        _aware(self.first_seen_at, "first_seen_at")
        _aware(self.last_observed_at, "last_observed_at")
        if self.last_observed_at < self.first_seen_at:
            raise ValueError("last observation must not precede first observation")
        if self.observation_status_changed_at is not None:
            _aware(self.observation_status_changed_at, "observation_status_changed_at")
        if self.asset_type is AssetType.PDF_DOCUMENT and self.current_validation_status is None:
            raise ValueError("PDF asset requires current validation status")
        if (
            self.asset_type is not AssetType.PDF_DOCUMENT
            and self.current_validation_status is not None
        ):
            raise ValueError("relational asset cannot have a PDF validation status")
        if self.consecutive_missing_count < 0:
            raise ValueError("missing count must not be negative")
        if self.asset_type is AssetType.MCP_TOOL:
            if self.current_tool_risk is None or self.current_execution_policy is None:
                raise ValueError("MCP tool requires current risk and execution policy")
        elif self.current_tool_risk is not None or self.current_execution_policy is not None:
            raise ValueError("only MCP tools can expose tool policy")


@dataclass(frozen=True, slots=True)
class IssueSubject:
    kind: str
    reference: str
    fingerprint: str
    document_location: str | None = None

    @classmethod
    def create(
        cls,
        kind: str,
        reference: str,
        document_location: str | None = None,
    ) -> IssueSubject:
        if kind not in {
            "DOCUMENT",
            "API_OPERATION",
            "MCP_RESOURCE",
            "MCP_TEMPLATE",
            "MCP_TOOL",
            "RUN",
        }:
            raise ValueError("issue subject kind is invalid")
        if not reference or len(reference) > 4096 or re.search(r"://[^/\s]*@", reference):
            raise ValueError("issue subject reference is invalid")
        if document_location is not None and len(document_location) > 2048:
            raise ValueError("issue document location is too long")
        return cls(
            kind=kind,
            reference=reference,
            fingerprint=hashlib.sha256(reference.encode()).hexdigest(),
            document_location=document_location,
        )


@dataclass(frozen=True, slots=True)
class AssetIssue:
    id: UUID
    tenant_id: str
    source_id: UUID
    run_id: UUID
    asset_id: UUID | None
    metadata_version_id: UUID | None
    canonical_path: str
    path_fingerprint: str
    code: IssueCode
    severity: IssueSeverity
    safe_message: str
    retryable: bool | None
    occurred_at: datetime
    subject: IssueSubject | None = None

    def __post_init__(self) -> None:
        if self.subject is None or self.subject.kind == "DOCUMENT":
            FileExternalIdentity(self.canonical_path)
        elif not 1 <= len(self.canonical_path) <= 1024:
            raise ValueError("issue canonical path must contain 1-1024 characters")
        _sha256(self.path_fingerprint, "path fingerprint")
        if self.subject is not None and self.path_fingerprint != self.subject.fingerprint:
            raise ValueError("issue path fingerprint must match the subject fingerprint")
        if not 1 <= len(self.safe_message) <= 256:
            raise ValueError("issue safe message must contain 1-256 characters")
        if self.metadata_version_id is not None and self.asset_id is None:
            raise ValueError("metadata version issue requires asset identity")
        _aware(self.occurred_at, "occurred_at")
