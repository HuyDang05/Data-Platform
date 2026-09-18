"""Closed v3 projections for shared catalog assets, including REST and MCP."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer1.contracts.v3.common import StrictLayer1V3Contract
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetIssue,
    CanonicalCapabilityMetadata,
    CanonicalFileMetadata,
    CanonicalMetadata,
    CanonicalMetadataLike,
    DataAsset,
    ExternalIdentity,
    FileExternalIdentity,
    McpResourceIdentity,
    McpToolIdentity,
    MetadataVersion,
    ObservationStatus,
)
from data_platform.shared.kernel.errors import redact_public_text


class RelationalIdentityV3(StrictLayer1V3Contract):
    identity_kind: Literal["RELATIONAL"] = "RELATIONAL"
    database_name: str
    schema_name: str
    object_name: str


class FileIdentityV3(StrictLayer1V3Contract):
    identity_kind: Literal["FILE"] = "FILE"
    relative_path: str = Field(min_length=1, max_length=1024)


class ApiOperationIdentityV3(StrictLayer1V3Contract):
    identity_kind: Literal["API_OPERATION"] = "API_OPERATION"
    method: Literal["GET", "HEAD", "OPTIONS", "TRACE", "POST", "PUT", "PATCH", "DELETE"]
    path: str = Field(pattern=r"^/", max_length=2048)


class McpResourceIdentityV3(StrictLayer1V3Contract):
    identity_kind: Literal["MCP_RESOURCE"] = "MCP_RESOURCE"
    resource_kind: Literal["RESOURCE", "TEMPLATE"]
    uri: str = Field(min_length=1, max_length=4096)


class McpToolIdentityV3(StrictLayer1V3Contract):
    identity_kind: Literal["MCP_TOOL"] = "MCP_TOOL"
    canonical_name: str = Field(min_length=1, max_length=128)


ExternalIdentityV3 = (
    RelationalIdentityV3
    | FileIdentityV3
    | ApiOperationIdentityV3
    | McpResourceIdentityV3
    | McpToolIdentityV3
)


class LegacyMetadataV3(StrictLayer1V3Contract):
    metadata_kind: Literal["RELATIONAL", "PDF_DOCUMENT"]
    payload: dict[str, Any]


class ApiOperationMetadataV3(StrictLayer1V3Contract):
    metadata_kind: Literal["API_OPERATION"] = "API_OPERATION"
    identity: ApiOperationIdentityV3
    tags: tuple[str, ...] = ()
    deprecated: bool = False
    parameters: tuple[dict[str, Any], ...] = ()
    request_bodies: tuple[dict[str, Any], ...] = ()
    responses: tuple[dict[str, Any], ...] = ()
    security_requirements: tuple[dict[str, Any], ...] = ()
    callbacks: tuple[dict[str, Any], ...] = ()
    service: dict[str, Any]
    specification: dict[str, Any]
    provenance: dict[str, Any]
    operation_id: str | None = None
    summary: str | None = None


class McpResourceMetadataV3(StrictLayer1V3Contract):
    metadata_kind: Literal["MCP_RESOURCE"] = "MCP_RESOURCE"
    identity: McpResourceIdentityV3
    provenance: dict[str, Any]
    name: str | None = None
    title: str | None = None
    description: str | None = None
    mime_type: str | None = None
    annotations: dict[str, Any] | None = None
    size: int | None = None


class McpToolMetadataV3(StrictLayer1V3Contract):
    metadata_kind: Literal["MCP_TOOL"] = "MCP_TOOL"
    identity: McpToolIdentityV3
    tool_risk: Literal["READ_ONLY_CANDIDATE", "SIDE_EFFECTING", "UNKNOWN"]
    execution_policy: Literal["DENY_AUTO_INVOKE", "READ_ONLY_ALLOWED", "HUMAN_APPROVAL_REQUIRED"]
    provenance: dict[str, Any]
    title: str | None = None
    description: str | None = None
    input_schema: dict[str, Any] | None = None
    output_schema: dict[str, Any] | None = None
    annotations: dict[str, Any] | None = None
    policy_version: str | None = None
    policy_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def risk_and_policy_must_be_an_allowed_pair(self) -> McpToolMetadataV3:
        allowed = {
            ("READ_ONLY_CANDIDATE", "READ_ONLY_ALLOWED"),
            ("SIDE_EFFECTING", "HUMAN_APPROVAL_REQUIRED"),
            ("SIDE_EFFECTING", "DENY_AUTO_INVOKE"),
            ("UNKNOWN", "DENY_AUTO_INVOKE"),
        }
        if (self.tool_risk, self.execution_policy) not in allowed:
            raise ValueError("tool risk and execution policy combination is not allowed")
        return self


CanonicalMetadataV3 = (
    LegacyMetadataV3 | ApiOperationMetadataV3 | McpResourceMetadataV3 | McpToolMetadataV3
)


class MetadataChangeV3(StrictLayer1V3Contract):
    change_type: str
    subject: str
    before: Any
    after: Any


class VersionComparisonV3(StrictLayer1V3Contract):
    asset_id: UUID
    from_version: int = Field(ge=1)
    to_version: int = Field(ge=1)
    changes: tuple[MetadataChangeV3, ...]


class MetadataVersionV3(StrictLayer1V3Contract):
    version_id: UUID
    version_number: int = Field(ge=1)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    fingerprint_algorithm: Literal["legacy-layer1", "sha256-jcs-f003-v1"]
    creating_run_id: UUID
    observed_at: datetime
    metadata: CanonicalMetadataV3
    changes: tuple[MetadataChangeV3, ...]


class AssetSummaryV3(StrictLayer1V3Contract):
    schema_version: Literal["3.0"] = "3.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    asset_id: UUID
    source_id: UUID
    external_identity: ExternalIdentityV3
    asset_type: Literal[
        "TABLE", "VIEW", "PDF_DOCUMENT", "API_OPERATION", "MCP_RESOURCE", "MCP_TOOL"
    ]
    lifecycle: Literal["ACTIVE", "MISSING", "DEPRECATED"]
    tool_risk: Literal["READ_ONLY_CANDIDATE", "SIDE_EFFECTING", "UNKNOWN"] | None = None
    execution_policy: (
        Literal["DENY_AUTO_INVOKE", "READ_ONLY_ALLOWED", "HUMAN_APPROVAL_REQUIRED"] | None
    ) = None
    current_version: int = Field(ge=1)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    first_seen_at: datetime
    last_observed_at: datetime
    last_observed_run_id: UUID
    consecutive_missing_count: int = Field(ge=0)


class AssetIssueV3(StrictLayer1V3Contract):
    issue_id: UUID
    source_id: UUID
    run_id: UUID
    asset_id: UUID | None = None
    metadata_version_id: UUID | None = None
    subject_kind: Literal[
        "DOCUMENT", "API_OPERATION", "MCP_RESOURCE", "MCP_TEMPLATE", "MCP_TOOL", "RUN"
    ]
    subject_reference: str = Field(min_length=1, max_length=4096)
    document_location: str | None = Field(default=None, max_length=2048)
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    severity: Literal["WARNING", "ERROR"]
    message: str = Field(min_length=1, max_length=256)
    retryable: bool | None = None
    occurred_at: datetime


class AssetDetailV3(StrictLayer1V3Contract):
    asset: AssetSummaryV3
    metadata: MetadataVersionV3
    recent_issues: tuple[AssetIssueV3, ...]


def identity_v3(identity: object) -> ExternalIdentityV3:
    if isinstance(identity, ApiOperationIdentity):
        return ApiOperationIdentityV3(
            method=cast(
                Literal["GET", "HEAD", "OPTIONS", "TRACE", "POST", "PUT", "PATCH", "DELETE"],
                identity.method,
            ),
            path=identity.path,
        )
    if isinstance(identity, McpResourceIdentity):
        return McpResourceIdentityV3(
            resource_kind=identity.resource_kind.value,
            uri=identity.uri,
        )
    if isinstance(identity, McpToolIdentity):
        return McpToolIdentityV3(canonical_name=identity.canonical_name)
    if isinstance(identity, FileExternalIdentity):
        return FileIdentityV3(relative_path=identity.relative_path)
    if not isinstance(identity, ExternalIdentity):
        raise ValueError("unsupported external identity")
    return RelationalIdentityV3(
        database_name=identity.database_name,
        schema_name=identity.schema_name,
        object_name=identity.object_name,
    )


def _public_lifecycle(status: ObservationStatus) -> Literal["ACTIVE", "MISSING", "DEPRECATED"]:
    if status is ObservationStatus.ACTIVE:
        return "ACTIVE"
    if status is ObservationStatus.DEPRECATED:
        return "DEPRECATED"
    return "MISSING"


def asset_summary_v3(asset: DataAsset) -> AssetSummaryV3:
    return AssetSummaryV3(
        asset_id=asset.id,
        source_id=asset.source_id,
        external_identity=identity_v3(asset.external_identity),
        asset_type=asset.asset_type.value,
        lifecycle=_public_lifecycle(asset.observation_status),
        tool_risk=asset.current_tool_risk.value if asset.current_tool_risk is not None else None,
        execution_policy=(
            asset.current_execution_policy.value
            if asset.current_execution_policy is not None
            else None
        ),
        current_version=asset.current_version_number,
        fingerprint=asset.current_fingerprint,
        first_seen_at=asset.first_seen_at,
        last_observed_at=asset.last_observed_at,
        last_observed_run_id=asset.last_observed_run_id,
        consecutive_missing_count=asset.consecutive_missing_count,
    )


def asset_issue_v3(issue: AssetIssue) -> AssetIssueV3:
    subject = issue.subject
    return AssetIssueV3(
        issue_id=issue.id,
        source_id=issue.source_id,
        run_id=issue.run_id,
        asset_id=issue.asset_id,
        metadata_version_id=issue.metadata_version_id,
        subject_kind=(
            subject.kind if subject is not None else "DOCUMENT"  # type: ignore[arg-type]
        ),
        subject_reference=subject.reference if subject is not None else issue.canonical_path,
        document_location=subject.document_location if subject is not None else None,
        code=issue.code.value,
        severity=issue.severity.value,
        message=redact_public_text(issue.safe_message),
        retryable=issue.retryable,
        occurred_at=issue.occurred_at,
    )


def _canonical_metadata_v3(metadata: CanonicalMetadataLike) -> CanonicalMetadataV3:
    if isinstance(metadata, CanonicalCapabilityMetadata):
        payload = dict(metadata.metadata)
        identity = identity_v3(metadata.identity)
        if metadata.asset_type.value == "API_OPERATION":
            return ApiOperationMetadataV3.model_validate(
                {
                    "metadata_kind": "API_OPERATION",
                    "identity": identity,
                    "provenance": metadata.provenance,
                    **payload,
                }
            )
        if metadata.asset_type.value == "MCP_RESOURCE":
            return McpResourceMetadataV3.model_validate(
                {
                    "metadata_kind": "MCP_RESOURCE",
                    "identity": identity,
                    "provenance": metadata.provenance,
                    **payload,
                }
            )
        return McpToolMetadataV3.model_validate(
            {
                "metadata_kind": "MCP_TOOL",
                "identity": identity,
                "provenance": metadata.provenance,
                **payload,
            }
        )
    if isinstance(metadata, CanonicalFileMetadata):
        return LegacyMetadataV3(
            metadata_kind="PDF_DOCUMENT",
            payload={"display_name": metadata.display_name},
        )
    if not isinstance(metadata, CanonicalMetadata):
        raise ValueError("unsupported canonical metadata")
    return LegacyMetadataV3(
        metadata_kind="RELATIONAL",
        payload={"identity": identity_v3(metadata.identity).model_dump()},
    )


def metadata_version_v3(version: MetadataVersion) -> MetadataVersionV3:
    return MetadataVersionV3(
        version_id=version.id,
        version_number=version.version_number,
        fingerprint=version.fingerprint,
        fingerprint_algorithm=version.fingerprint_algorithm,  # type: ignore[arg-type]
        creating_run_id=version.creating_run_id,
        observed_at=version.observed_at,
        metadata=_canonical_metadata_v3(version.canonical_metadata),
        changes=tuple(
            MetadataChangeV3(
                change_type=item.change_type.value,
                subject=item.subject,
                before=item.before,
                after=item.after,
            )
            for item in version.structured_diff
        ),
    )


def asset_detail_v3(
    asset: DataAsset,
    version: MetadataVersion,
    issues: tuple[AssetIssue, ...],
) -> AssetDetailV3:
    return AssetDetailV3(
        asset=asset_summary_v3(asset),
        metadata=metadata_version_v3(version),
        recent_issues=tuple(asset_issue_v3(issue) for issue in issues[:20]),
    )
