"""Closed v2 projections for relational and PDF catalog assets."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import Field

from data_platform.layer1.contracts.v2.common import StrictLayer1V2Contract
from data_platform.layer1.domain.metadata import (
    AssetIssue,
    CanonicalFileMetadata,
    CanonicalMetadata,
    DataAsset,
    ExternalIdentity,
    FileExternalIdentity,
    MetadataVersion,
)


class RelationalIdentityV2(StrictLayer1V2Contract):
    identity_kind: Literal["RELATIONAL"] = "RELATIONAL"
    database_name: str
    schema_name: str
    object_name: str


class FileIdentityV2(StrictLayer1V2Contract):
    identity_kind: Literal["FILE"] = "FILE"
    relative_path: str = Field(min_length=1, max_length=1024)


class ChecksumV2(StrictLayer1V2Contract):
    status: Literal["AVAILABLE", "UNAVAILABLE"]
    algorithm: Literal["SHA-256"] | None
    value: str | None = Field(pattern=r"^[a-f0-9]{64}$")


class PdfPropertiesV2(StrictLayer1V2Contract):
    format_version: str | None = None
    page_count: int | None = Field(default=None, ge=0)
    encrypted: bool
    corrupted: bool
    title: str | None = None
    author: str | None = None


class SourcePropertiesV2(StrictLayer1V2Contract):
    last_modified: datetime | None = None
    etag: str | None = None
    storage_version_id: str | None = None


class PdfMetadataV2(StrictLayer1V2Contract):
    metadata_kind: Literal["PDF_DOCUMENT"] = "PDF_DOCUMENT"
    identity: FileIdentityV2
    display_name: str = Field(min_length=1, max_length=1024)
    extension: str | None = None
    size_bytes: int = Field(ge=0)
    declared_media_type: str | None = None
    detected_media_type: str | None = None
    checksum: ChecksumV2
    validation_status: Literal["VALID", "ENCRYPTED", "INVALID", "CORRUPTED", "UNREADABLE"]
    pdf: PdfPropertiesV2
    source_properties: SourcePropertiesV2


class RelationalFieldV2(StrictLayer1V2Contract):
    name: str
    ordinal_position: int = Field(ge=1)
    source_datatype: str
    canonical_datatype: str
    nullable: bool
    primary_key_ordinal: int | None = Field(default=None, ge=1)
    safe_default_expression: str | None = None
    comment: str | None = None


class RelationalRelationshipV2(StrictLayer1V2Contract):
    relationship_type: Literal["FOREIGN_KEY"] = "FOREIGN_KEY"
    source_columns: tuple[str, ...]
    target: RelationalIdentityV2
    target_columns: tuple[str, ...]
    resolution_status: Literal["RESOLVED", "EXTERNAL"]
    target_asset_id: UUID | None


class RelationalMetadataV2(StrictLayer1V2Contract):
    metadata_kind: Literal["RELATIONAL"] = "RELATIONAL"
    identity: RelationalIdentityV2
    object_comment: str | None
    fields: tuple[RelationalFieldV2, ...]
    relationships: tuple[RelationalRelationshipV2, ...]


class MetadataDiffV2(StrictLayer1V2Contract):
    change_type: Literal[
        "FIELD_ADDED",
        "FIELD_REMOVED",
        "FIELD_TYPE_CHANGED",
        "FIELD_NULLABILITY_CHANGED",
        "PRIMARY_KEY_CHANGED",
        "FOREIGN_KEY_CHANGED",
        "CONTENT_CHECKSUM_CHANGED",
        "CHECKSUM_STATUS_CHANGED",
        "SIZE_CHANGED",
        "MEDIA_TYPE_CHANGED",
        "VALIDATION_STATUS_CHANGED",
        "PDF_VERSION_CHANGED",
        "PAGE_COUNT_CHANGED",
        "ENCRYPTION_STATUS_CHANGED",
        "DOCUMENT_METADATA_CHANGED",
    ]
    subject: str
    before: Any
    after: Any


class MetadataVersionV2(StrictLayer1V2Contract):
    version_id: UUID
    version_number: int = Field(ge=1)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    creating_run_id: UUID
    observed_at: datetime
    metadata: RelationalMetadataV2 | PdfMetadataV2
    diff: tuple[MetadataDiffV2, ...]


class AssetSummaryV2(StrictLayer1V2Contract):
    schema_version: Literal["2.0"] = "2.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    asset_id: UUID
    source_id: UUID
    external_identity: RelationalIdentityV2 | FileIdentityV2
    asset_type: Literal["TABLE", "VIEW", "PDF_DOCUMENT"]
    observation_status: Literal["ACTIVE", "NOT_OBSERVED"]
    validation_status: (
        Literal["VALID", "ENCRYPTED", "INVALID", "CORRUPTED", "UNREADABLE"] | None
    ) = None
    current_version: int = Field(ge=1)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    last_observed_at: datetime
    last_observed_run_id: UUID
    observation_status_run_id: UUID
    observation_status_changed_at: datetime


class AssetIssueV2(StrictLayer1V2Contract):
    issue_id: UUID
    source_id: UUID
    run_id: UUID
    asset_id: UUID | None
    metadata_version_id: UUID | None
    canonical_path: str = Field(min_length=1, max_length=1024)
    code: Literal[
        "UNSUPPORTED_FILE_TYPE",
        "MIME_MISMATCH",
        "INVALID_PDF",
        "ENCRYPTED_PDF",
        "CORRUPTED_PDF",
        "FILE_TOO_LARGE",
        "CHECKSUM_UNAVAILABLE",
        "FILE_READ_ERROR",
        "FILE_DISAPPEARED_DURING_SCAN",
        "OBJECT_CHANGED_DURING_SCAN",
    ]
    severity: Literal["WARNING", "ERROR"]
    message: str = Field(min_length=1, max_length=256)
    retryable: bool | None
    occurred_at: datetime


class AssetDetailV2(StrictLayer1V2Contract):
    asset: AssetSummaryV2
    first_seen_at: datetime
    last_observed_at: datetime
    metadata: MetadataVersionV2
    recent_issues: tuple[AssetIssueV2, ...]


def identity_v2(identity: object) -> RelationalIdentityV2 | FileIdentityV2:
    if isinstance(identity, FileExternalIdentity):
        return FileIdentityV2(relative_path=identity.relative_path)
    if not isinstance(identity, ExternalIdentity):
        raise ValueError("v2 identity mapping does not support capability identities")
    return RelationalIdentityV2(
        database_name=identity.database_name,
        schema_name=identity.schema_name,
        object_name=identity.object_name,
    )


def asset_summary_v2(asset: DataAsset) -> AssetSummaryV2:
    return AssetSummaryV2(
        asset_id=asset.id,
        source_id=asset.source_id,
        external_identity=identity_v2(asset.external_identity),
        asset_type=cast(Literal["TABLE", "VIEW", "PDF_DOCUMENT"], asset.asset_type.value),
        observation_status=cast(Literal["ACTIVE", "NOT_OBSERVED"], asset.observation_status.value),
        validation_status=(
            asset.current_validation_status.value if asset.current_validation_status else None
        ),
        current_version=asset.current_version_number,
        fingerprint=asset.current_fingerprint,
        last_observed_at=asset.last_observed_at,
        last_observed_run_id=asset.last_observed_run_id,
        observation_status_run_id=asset.observation_status_run_id or asset.last_observed_run_id,
        observation_status_changed_at=asset.observation_status_changed_at or asset.last_observed_at,
    )


def metadata_version_v2(version: MetadataVersion) -> MetadataVersionV2:
    metadata = version.canonical_metadata
    if isinstance(metadata, CanonicalFileMetadata):
        projected: RelationalMetadataV2 | PdfMetadataV2 = PdfMetadataV2(
            identity=FileIdentityV2(relative_path=metadata.identity.relative_path),
            display_name=metadata.display_name,
            extension=metadata.extension,
            size_bytes=metadata.size_bytes,
            declared_media_type=metadata.declared_media_type,
            detected_media_type=metadata.detected_media_type,
            checksum=ChecksumV2(
                status=metadata.checksum.status.value,
                algorithm=metadata.checksum.algorithm,  # type: ignore[arg-type]
                value=metadata.checksum.value,
            ),
            validation_status=metadata.validation_status.value,
            pdf=PdfPropertiesV2(
                format_version=metadata.pdf.format_version,
                page_count=metadata.pdf.page_count,
                encrypted=metadata.pdf.encrypted,
                corrupted=metadata.pdf.corrupted,
                title=metadata.pdf.title,
                author=metadata.pdf.author,
            ),
            source_properties=SourcePropertiesV2(
                last_modified=metadata.source_properties.last_modified,
                etag=metadata.source_properties.etag,
                storage_version_id=metadata.source_properties.storage_version_id,
            ),
        )
    elif isinstance(metadata, CanonicalMetadata):
        projected = _relational_metadata_v2(metadata)
    else:
        raise ValueError("v2 metadata mapping does not support capability metadata")
    return MetadataVersionV2(
        version_id=version.id,
        version_number=version.version_number,
        fingerprint=version.fingerprint,
        creating_run_id=version.creating_run_id,
        observed_at=version.observed_at,
        metadata=projected,
        diff=tuple(
            MetadataDiffV2(
                change_type=cast(Any, item.change_type.value),
                subject=item.subject,
                before=item.before,
                after=item.after,
            )
            for item in version.structured_diff
        ),
    )


def _relational_metadata_v2(metadata: CanonicalMetadata) -> RelationalMetadataV2:
    return RelationalMetadataV2(
        identity=identity_v2(metadata.identity),  # type: ignore[arg-type]
        object_comment=metadata.object_comment,
        fields=tuple(
            RelationalFieldV2(
                name=field.name,
                ordinal_position=field.ordinal_position,
                source_datatype=field.source_datatype,
                canonical_datatype=field.canonical_datatype.value,
                nullable=field.nullable,
                primary_key_ordinal=field.primary_key_ordinal,
                safe_default_expression=field.safe_default_expression,
                comment=field.comment,
            )
            for field in metadata.fields
        ),
        relationships=tuple(
            RelationalRelationshipV2(
                source_columns=item.source_columns,
                target=identity_v2(item.target),  # type: ignore[arg-type]
                target_columns=item.target_columns,
                resolution_status=item.resolution_status.value,
                target_asset_id=item.target_asset_id,
            )
            for item in metadata.relationships
        ),
    )


def asset_issue_v2(issue: AssetIssue) -> AssetIssueV2:
    return AssetIssueV2(
        issue_id=issue.id,
        source_id=issue.source_id,
        run_id=issue.run_id,
        asset_id=issue.asset_id,
        metadata_version_id=issue.metadata_version_id,
        canonical_path=issue.canonical_path,
        code=cast(
            Literal[
                "UNSUPPORTED_FILE_TYPE",
                "MIME_MISMATCH",
                "INVALID_PDF",
                "ENCRYPTED_PDF",
                "CORRUPTED_PDF",
                "FILE_TOO_LARGE",
                "CHECKSUM_UNAVAILABLE",
                "FILE_READ_ERROR",
                "FILE_DISAPPEARED_DURING_SCAN",
                "OBJECT_CHANGED_DURING_SCAN",
            ],
            issue.code.value,
        ),
        severity=issue.severity.value,
        message=issue.safe_message,
        retryable=issue.retryable,
        occurred_at=issue.occurred_at,
    )
