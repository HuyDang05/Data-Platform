"""SQLAlchemy transaction boundary and domain mappers for the Layer 1 catalog."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import Select, and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1.application.ports.catalog import OperationClaim
from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot
from data_platform.layer1.contracts.errors import (
    ConflictError,
    Layer1V6ErrorCode,
    ReviewContractError,
)
from data_platform.layer1.domain.catalog_projection import DesiredCatalogProjection
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    ClassificationRun,
    ClassificationStage,
    ComponentVersionSet,
)
from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentChunk,
    DocumentIndex,
    DocumentIndexState,
    DocumentRole,
    DocumentVersion,
    IndexSnapshot,
    IndexSnapshotState,
)
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetIssue,
    AssetRelationship,
    AssetType,
    CanonicalAssetCandidate,
    CanonicalCapabilityAssetCandidate,
    CanonicalCapabilityMetadata,
    CanonicalDataType,
    CanonicalFileAssetCandidate,
    CanonicalFileMetadata,
    CanonicalMetadata,
    CanonicalMetadataLike,
    ChangeType,
    Checksum,
    ChecksumStatus,
    DataAsset,
    DeclaredTypeIdentity,
    ExternalIdentity,
    FileExternalIdentity,
    FileSourceProperties,
    IssueCode,
    IssueSeverity,
    IssueSubject,
    McpResourceIdentity,
    McpResourceKind,
    McpToolIdentity,
    MetadataDiff,
    MetadataVersion,
    ObservationStatus,
    PdfProperties,
    RelationshipType,
    ResolutionStatus,
    SchemaField,
    ToolExecutionPolicy,
    ToolRiskClassification,
    ValidationStatus,
    diff_canonical_capability_metadata,
    diff_canonical_file_metadata,
    diff_canonical_metadata,
    external_identity_fingerprint,
)
from data_platform.layer1.domain.operation import (
    DispatchState,
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
)
from data_platform.layer1.domain.processing_plan import ProcessingPlan
from data_platform.layer1.domain.publication import Publication, PublicationAttempt
from data_platform.layer1.domain.publication_outbox import PublicationOutboxEvent
from data_platform.layer1.domain.publication_states import (
    CatalogTrustState,
    OutboxState,
    ProcessingPlanStatus,
    PublicationStatus,
)
from data_platform.layer1.domain.review_states import (
    AssignmentStatus,
    QuorumStatus,
    ReviewTaskStatus,
    SlaStatus,
)
from data_platform.layer1.domain.review_task import (
    ReviewerRole,
    ReviewPriority,
    ReviewTask,
    ReviewType,
)
from data_platform.layer1.domain.scope import (
    CandidateType,
    CapabilityDiscoveryScope,
    CapabilityKind,
    CapabilityScopeRule,
    DiscoveryScope,
    DiscoveryScopeLike,
    FileDiscoveryScope,
    FileScopeRule,
    ObjectType,
    ScopeEffect,
    ScopeKind,
    ScopeRule,
)
from data_platform.layer1.domain.source import (
    AddressingStyle,
    ConfigurationKind,
    FileCollectionConfiguration,
    ProtocolSourceConfiguration,
    RegisteredSource,
    SourceConfiguration,
    SourceConfigurationLike,
    SourceHealth,
    SourceLifecycle,
    SourceType,
    SslMode,
)
from data_platform.layer1.infrastructure.db.models import (
    AnnotationProposalModel,
    AssetIssueModel,
    CatalogProjectionModel,
    CatalogReferenceModel,
    ClassificationRunModel,
    ConflictReportModel,
    ContextPackageModel,
    DataAssetModel,
    DiscoveryScopeModel,
    DocumentChunkModel,
    DocumentIndexModel,
    DocumentVersionModel,
    EvidenceLinkModel,
    FeedbackRecordModel,
    FieldCorrectionModel,
    GlossaryCandidateModel,
    IndexSnapshotModel,
    MetadataVersionModel,
    OperationRequestModel,
    OperationRunModel,
    ProcessingPlanModel,
    PublicationAttemptModel,
    PublicationModel,
    PublicationOutboxEventModel,
    PublishEligibilityModel,
    ReconciliationReportModel,
    RegisteredSourceModel,
    RetrievalRunModel,
    ReverificationLinkModel,
    ReviewAssignmentModel,
    ReviewDecisionModel,
    ReviewOutboxEventModel,
    ReviewTaskModel,
    ReviewVoteModel,
    RuleSignalModel,
    SafetyDecisionModel,
    SemanticClaimModel,
    SourceConfigurationModel,
    VerifiedAnnotationModel,
)

_OPERATION_CLAIM_LEASE = timedelta(seconds=30)
_MISSING_BEFORE_DEPRECATED = 3


def _capability_tool_policy(
    metadata: CanonicalCapabilityMetadata,
) -> tuple[ToolRiskClassification | None, ToolExecutionPolicy | None]:
    if metadata.asset_type is not AssetType.MCP_TOOL:
        return None, None
    raw_risk = metadata.metadata.get("tool_risk")
    raw_policy = metadata.metadata.get("execution_policy")
    risk = (
        ToolRiskClassification(str(raw_risk))
        if raw_risk is not None
        else ToolRiskClassification.UNKNOWN
    )
    policy = (
        ToolExecutionPolicy(str(raw_policy))
        if raw_policy is not None
        else ToolExecutionPolicy.DENY_AUTO_INVOKE
    )
    return risk, policy


def _is_file_missing_eligible(
    asset: DataAsset,
    scope: FileDiscoveryScope,
    *,
    present_identity_fingerprints: frozenset[str],
    inconclusive_identity_fingerprints: frozenset[str],
) -> bool:
    """Return whether a prior active PDF is absent from this exact complete scope."""
    if (
        asset.asset_type is not AssetType.PDF_DOCUMENT
        or asset.observation_status is not ObservationStatus.ACTIVE
        or not isinstance(asset.external_identity, FileExternalIdentity)
        or not scope.includes(asset.external_identity.relative_path, CandidateType.PDF)
    ):
        return False
    observed_identities = present_identity_fingerprints | inconclusive_identity_fingerprints
    return asset.external_identity_fingerprint not in observed_identities


def _capability_kind_for_asset(asset: DataAsset) -> CapabilityKind | None:
    identity = asset.external_identity
    if isinstance(identity, McpToolIdentity):
        return CapabilityKind.TOOL
    if isinstance(identity, McpResourceIdentity):
        if identity.resource_kind is McpResourceKind.TEMPLATE:
            return CapabilityKind.RESOURCE_TEMPLATE
        return CapabilityKind.RESOURCE
    return None


def _is_capability_missing_eligible(
    asset: DataAsset,
    scope: CapabilityDiscoveryScope,
    *,
    present_identity_fingerprints: frozenset[str],
    inconclusive_identity_fingerprints: frozenset[str],
) -> bool:
    """Return whether a prior in-scope capability is absent from a complete snapshot."""
    if asset.observation_status is ObservationStatus.DEPRECATED:
        return False
    observed_identities = present_identity_fingerprints | inconclusive_identity_fingerprints
    if asset.external_identity_fingerprint in observed_identities:
        return False
    identity = asset.external_identity
    if isinstance(identity, ApiOperationIdentity):
        if scope.scope_kind is not ScopeKind.API_OPERATION:
            return False
        return scope.includes(identity.method, identity.path)
    kind = _capability_kind_for_asset(asset)
    if kind is None or scope.scope_kind is not ScopeKind.MCP_CAPABILITY:
        return False
    if isinstance(identity, McpToolIdentity):
        reference = identity.canonical_name
    elif isinstance(identity, McpResourceIdentity):
        reference = identity.uri
    else:
        return False
    return scope.includes_capability(kind, reference)


def _source_from_model(row: RegisteredSourceModel) -> RegisteredSource:
    return RegisteredSource(
        id=row.id,
        tenant_id=row.tenant_id,
        source_type=SourceType(row.source_type),
        display_name=row.display_name,
        normalized_name=row.normalized_name,
        description=row.description,
        logical_endpoint_fingerprint=row.logical_endpoint_fingerprint,
        lifecycle=SourceLifecycle(row.lifecycle),
        health=SourceHealth(row.health),
        current_configuration_version=row.current_configuration_version,
        current_scope_version=row.current_scope_version,
        latest_connection_run_id=row.latest_connection_run_id,
        latest_discovery_run_id=row.latest_discovery_run_id,
        first_created_at=row.first_created_at,
        updated_at=row.updated_at,
        row_version=row.row_version,
    )


def _source_model(source: RegisteredSource) -> RegisteredSourceModel:
    return RegisteredSourceModel(
        id=source.id,
        tenant_id=source.tenant_id,
        source_type=source.source_type.value,
        display_name=source.display_name,
        normalized_name=source.normalized_name,
        description=source.description,
        logical_endpoint_fingerprint=source.logical_endpoint_fingerprint,
        lifecycle=source.lifecycle.value,
        health=source.health.value,
        current_configuration_version=source.current_configuration_version,
        current_scope_version=source.current_scope_version,
        latest_connection_run_id=source.latest_connection_run_id,
        latest_discovery_run_id=source.latest_discovery_run_id,
        first_created_at=source.first_created_at,
        updated_at=source.updated_at,
        row_version=source.row_version,
    )


def _configuration_from_model(row: SourceConfigurationModel) -> SourceConfigurationLike:
    kind = ConfigurationKind(row.configuration_kind)
    if kind in {
        ConfigurationKind.OPENAPI,
        ConfigurationKind.MCP_STREAMABLE_HTTP,
        ConfigurationKind.MCP_TRUSTED_STDIO,
    }:
        payload = cast(dict[str, Any], row.configuration_payload)
        return ProtocolSourceConfiguration(
            id=row.id,
            tenant_id=row.tenant_id,
            source_id=row.source_id,
            version_number=row.version_number,
            configuration_kind=kind,
            profile=str(payload["profile"]),
            logical_reference=str(payload["logical_reference"]),
            payload=cast(dict[str, object], payload.get("payload", {})),
            credential_ref=row.credential_ref,
            endpoint_fingerprint=row.endpoint_fingerprint,
            created_by=row.created_by,
            created_at=row.created_at,
        )
    if kind is ConfigurationKind.S3_COMPATIBLE_PDF:
        payload = cast(dict[str, Any], row.configuration_payload)
        if row.credential_ref is None:
            raise ValueError("PDF configuration payload is incomplete")
        return FileCollectionConfiguration(
            id=row.id,
            tenant_id=row.tenant_id,
            source_id=row.source_id,
            version_number=row.version_number,
            endpoint_origin=str(payload["endpoint_origin"]),
            bucket=str(payload["bucket"]),
            root_prefix=str(payload["root_prefix"]),
            region=cast(str | None, payload.get("region")),
            addressing_style=AddressingStyle(str(payload["addressing_style"])),
            credential_ref=row.credential_ref,
            endpoint_fingerprint=row.endpoint_fingerprint,
            created_by=row.created_by,
            created_at=row.created_at,
        )
    if (
        row.host is None
        or row.port is None
        or row.database_name is None
        or row.ssl_mode is None
        or row.credential_ref is None
    ):
        raise ValueError("PostgreSQL configuration payload is incomplete")
    return SourceConfiguration(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        version_number=row.version_number,
        host=row.host,
        port=row.port,
        database_name=row.database_name,
        credential_ref=row.credential_ref,
        ssl_mode=SslMode(row.ssl_mode),
        endpoint_fingerprint=row.endpoint_fingerprint,
        created_by=row.created_by,
        created_at=row.created_at,
    )


def _configuration_model(configuration: SourceConfigurationLike) -> SourceConfigurationModel:
    if isinstance(configuration, ProtocolSourceConfiguration):
        return SourceConfigurationModel(
            id=configuration.id,
            tenant_id=configuration.tenant_id,
            source_id=configuration.source_id,
            version_number=configuration.version_number,
            configuration_kind=configuration.configuration_kind.value,
            configuration_payload={
                "profile": configuration.profile,
                "logical_reference": configuration.logical_reference,
                "payload": configuration.payload,
            },
            host=None,
            port=None,
            database_name=None,
            credential_ref=configuration.credential_ref,
            ssl_mode=None,
            endpoint_fingerprint=configuration.endpoint_fingerprint,
            created_by=configuration.created_by,
            created_at=configuration.created_at,
        )
    if isinstance(configuration, FileCollectionConfiguration):
        return SourceConfigurationModel(
            id=configuration.id,
            tenant_id=configuration.tenant_id,
            source_id=configuration.source_id,
            version_number=configuration.version_number,
            configuration_kind=configuration.configuration_kind.value,
            configuration_payload={
                "endpoint_origin": configuration.endpoint_origin,
                "bucket": configuration.bucket,
                "root_prefix": configuration.root_prefix,
                "region": configuration.region,
                "addressing_style": configuration.addressing_style.value,
            },
            host=None,
            port=None,
            database_name=None,
            credential_ref=configuration.credential_ref,
            ssl_mode=None,
            endpoint_fingerprint=configuration.endpoint_fingerprint,
            created_by=configuration.created_by,
            created_at=configuration.created_at,
        )
    return SourceConfigurationModel(
        id=configuration.id,
        tenant_id=configuration.tenant_id,
        source_id=configuration.source_id,
        version_number=configuration.version_number,
        configuration_kind=configuration.configuration_kind.value,
        configuration_payload=None,
        host=configuration.host,
        port=configuration.port,
        database_name=configuration.database_name,
        credential_ref=configuration.credential_ref,
        ssl_mode=configuration.ssl_mode.value,
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_by=configuration.created_by,
        created_at=configuration.created_at,
    )


def _rule_from_dict(value: dict[str, Any]) -> ScopeRule:
    return ScopeRule(
        effect=ScopeEffect(str(value["effect"])),
        schema_pattern=str(value["schema_pattern"]),
        object_pattern=str(value["object_pattern"]),
        object_types=tuple(ObjectType(str(item)) for item in value["object_types"]),
    )


def _scope_from_model(row: DiscoveryScopeModel) -> DiscoveryScopeLike:
    scope_kind = ScopeKind(row.scope_kind)
    if scope_kind in {ScopeKind.API_OPERATION, ScopeKind.MCP_CAPABILITY}:
        return CapabilityDiscoveryScope(
            id=row.id,
            tenant_id=row.tenant_id,
            source_id=row.source_id,
            version_number=row.version_number,
            scope_kind=scope_kind,
            rules=tuple(
                CapabilityScopeRule(
                    effect=ScopeEffect(str(rule["effect"])),
                    path_pattern=cast(str | None, rule.get("path_pattern")),
                    methods=tuple(str(item) for item in rule.get("methods", ())),
                    tags=tuple(str(item) for item in rule.get("tags", ())),
                    capability_kinds=tuple(
                        CapabilityKind(str(item)) for item in rule.get("capability_kinds", ())
                    ),
                    identity_pattern=cast(str | None, rule.get("identity_pattern")),
                )
                for rule in row.rules
            ),
            fingerprint=row.scope_fingerprint,
            created_by=row.created_by,
            created_at=row.created_at,
        )
    if scope_kind is ScopeKind.FILE_PATH:
        return FileDiscoveryScope(
            id=row.id,
            tenant_id=row.tenant_id,
            source_id=row.source_id,
            version_number=row.version_number,
            rules=tuple(
                FileScopeRule(
                    effect=ScopeEffect(str(rule["effect"])),
                    path_pattern=str(rule["path_pattern"]),
                    candidate_type=CandidateType(str(rule["candidate_type"])),
                )
                for rule in row.rules
            ),
            fingerprint=row.scope_fingerprint,
            created_by=row.created_by,
            created_at=row.created_at,
        )
    return DiscoveryScope(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        version_number=row.version_number,
        rules=tuple(_rule_from_dict(rule) for rule in row.rules),
        fingerprint=row.scope_fingerprint,
        created_by=row.created_by,
        created_at=row.created_at,
    )


def _scope_model(scope: DiscoveryScopeLike) -> DiscoveryScopeModel:
    return DiscoveryScopeModel(
        id=scope.id,
        tenant_id=scope.tenant_id,
        source_id=scope.source_id,
        version_number=scope.version_number,
        scope_kind=scope.scope_kind.value,
        rules=[rule.canonical() for rule in scope.rules],
        scope_fingerprint=scope.fingerprint,
        created_by=scope.created_by,
        created_at=scope.created_at,
    )


def _run_from_model(row: OperationRunModel) -> OperationRun:
    return OperationRun(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        operation_type=OperationType(row.operation_type),
        state=OperationState(row.state),
        dispatch_state=DispatchState(row.dispatch_state),
        configuration_version=row.configuration_version,
        scope_version=row.scope_version,
        request_fingerprint=row.request_fingerprint,
        correlation_id=row.correlation_id,
        execution_token=row.execution_token,
        dispatch_attempt_count=row.dispatch_attempt_count,
        execution_attempt_count=row.execution_attempt_count,
        deadline_at=row.deadline_at,
        result_summary=row.result_summary,
        error_code=row.error_code,
        error_message=row.error_message,
        retryable=row.retryable,
        created_at=row.created_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
        updated_at=row.updated_at,
        row_version=row.row_version,
    )


def _run_model(run: OperationRun) -> OperationRunModel:
    return OperationRunModel(
        id=run.id,
        tenant_id=run.tenant_id,
        source_id=run.source_id,
        operation_type=run.operation_type.value,
        state=run.state.value,
        dispatch_state=run.dispatch_state.value,
        configuration_version=run.configuration_version,
        scope_version=run.scope_version,
        request_fingerprint=run.request_fingerprint,
        correlation_id=run.correlation_id,
        execution_token=run.execution_token,
        dispatch_attempt_count=run.dispatch_attempt_count,
        execution_attempt_count=run.execution_attempt_count,
        deadline_at=run.deadline_at,
        result_summary=dict(run.result_summary) if run.result_summary is not None else None,
        error_code=run.error_code,
        error_message=run.error_message,
        retryable=run.retryable,
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
        updated_at=run.updated_at,
        row_version=run.row_version,
    )


def _request_model(request: OperationRequest) -> OperationRequestModel:
    return OperationRequestModel(
        tenant_id=request.tenant_id,
        source_id=request.source_id,
        operation_type=request.operation_type.value,
        idempotency_key=request.idempotency_key,
        request_fingerprint=request.request_fingerprint,
        run_id=request.run_id,
        created_at=request.created_at,
    )


def _request_from_model(row: OperationRequestModel) -> OperationRequest:
    return OperationRequest(
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        operation_type=OperationType(row.operation_type),
        idempotency_key=row.idempotency_key,
        request_fingerprint=row.request_fingerprint,
        run_id=row.run_id,
        created_at=row.created_at,
    )


def _apply_source(row: RegisteredSourceModel, source: RegisteredSource) -> None:
    row.logical_endpoint_fingerprint = source.logical_endpoint_fingerprint
    row.lifecycle = source.lifecycle.value
    row.health = source.health.value
    row.current_configuration_version = source.current_configuration_version
    row.current_scope_version = source.current_scope_version
    row.latest_connection_run_id = source.latest_connection_run_id
    row.latest_discovery_run_id = source.latest_discovery_run_id
    row.updated_at = source.updated_at
    row.row_version = source.row_version


def _apply_run(row: OperationRunModel, run: OperationRun) -> None:
    row.state = run.state.value
    row.dispatch_state = run.dispatch_state.value
    row.execution_token = run.execution_token
    row.dispatch_attempt_count = run.dispatch_attempt_count
    row.execution_attempt_count = run.execution_attempt_count
    row.result_summary = dict(run.result_summary) if run.result_summary is not None else None
    row.error_code = run.error_code
    row.error_message = run.error_message
    row.retryable = run.retryable
    row.started_at = run.started_at
    row.completed_at = run.completed_at
    row.updated_at = run.updated_at
    row.row_version = run.row_version


def _identity(
    value: dict[str, Any],
) -> (
    ExternalIdentity
    | FileExternalIdentity
    | ApiOperationIdentity
    | McpResourceIdentity
    | McpToolIdentity
):
    identity_kind = value.get("identity_kind")
    if identity_kind == "API_OPERATION":
        return ApiOperationIdentity(method=str(value["method"]), path=str(value["path"]))
    if identity_kind == "MCP_RESOURCE":
        return McpResourceIdentity(
            resource_kind=McpResourceKind(str(value["resource_kind"])),
            uri=str(value["uri"]),
        )
    if identity_kind == "MCP_TOOL":
        return McpToolIdentity(canonical_name=str(value["canonical_name"]))
    if identity_kind == "FILE" or "relative_path" in value:
        return FileExternalIdentity(relative_path=str(value["relative_path"]))
    return ExternalIdentity(
        database_name=str(value["database_name"]),
        schema_name=str(value["schema_name"]),
        object_name=str(value["object_name"]),
    )


def _identity_dict(
    value: (
        ExternalIdentity
        | FileExternalIdentity
        | ApiOperationIdentity
        | McpResourceIdentity
        | McpToolIdentity
    ),
) -> dict[str, str]:
    if isinstance(value, ApiOperationIdentity):
        return {
            "identity_kind": "API_OPERATION",
            "method": value.method,
            "path": value.path,
        }
    if isinstance(value, McpResourceIdentity):
        return {
            "identity_kind": "MCP_RESOURCE",
            "resource_kind": value.resource_kind.value,
            "uri": value.uri,
        }
    if isinstance(value, McpToolIdentity):
        return {
            "identity_kind": "MCP_TOOL",
            "canonical_name": value.canonical_name,
        }
    if isinstance(value, FileExternalIdentity):
        return {"identity_kind": "FILE", "relative_path": value.relative_path}
    return asdict(value)


def _field(value: dict[str, Any]) -> SchemaField:
    declared = cast(dict[str, Any], value["declared_type_identity"])
    return SchemaField(
        name=str(value["name"]),
        ordinal_position=int(value["ordinal_position"]),
        source_datatype=str(value["source_datatype"]),
        declared_type_identity=DeclaredTypeIdentity(
            schema_name=str(declared["schema_name"]),
            type_name=str(declared["type_name"]),
            category=cast(str | None, declared.get("category")),
        ),
        canonical_datatype=CanonicalDataType(str(value["canonical_datatype"])),
        nullable=bool(value["nullable"]),
        safe_default_expression=cast(str | None, value.get("safe_default_expression")),
        comment=cast(str | None, value.get("comment")),
        primary_key_ordinal=cast(int | None, value.get("primary_key_ordinal")),
    )


def _relationship(value: dict[str, Any]) -> AssetRelationship:
    target_id = value.get("target_asset_id")
    return AssetRelationship(
        relationship_type=RelationshipType(str(value["relationship_type"])),
        source_columns=tuple(str(item) for item in value["source_columns"]),
        target=cast(ExternalIdentity, _identity(cast(dict[str, Any], value["target"]))),
        target_columns=tuple(str(item) for item in value["target_columns"]),
        resolution_status=ResolutionStatus(str(value["resolution_status"])),
        target_asset_id=UUID(str(target_id)) if target_id is not None else None,
    )


def _canonical_metadata(value: dict[str, Any]) -> CanonicalMetadataLike:
    if value.get("metadata_kind") in {
        AssetType.API_OPERATION.value,
        AssetType.MCP_RESOURCE.value,
        AssetType.MCP_TOOL.value,
    }:
        return CanonicalCapabilityMetadata(
            asset_type=AssetType(str(value["metadata_kind"])),
            identity=cast(
                ApiOperationIdentity | McpResourceIdentity | McpToolIdentity,
                _identity(cast(dict[str, Any], value["identity"])),
            ),
            display_name=str(value["display_name"]),
            metadata=cast(dict[str, object], value["metadata"]),
            provenance=cast(dict[str, object], value["provenance"]),
        )
    if value.get("metadata_kind") == AssetType.PDF_DOCUMENT.value:
        identity = cast(dict[str, Any], value["identity"])
        checksum = cast(dict[str, Any], value["checksum"])
        pdf = cast(dict[str, Any], value["pdf"])
        source = cast(dict[str, Any], value["source_properties"])
        last_modified = cast(str | None, source.get("last_modified"))
        return CanonicalFileMetadata(
            identity=cast(FileExternalIdentity, _identity(identity)),
            display_name=str(value["display_name"]),
            extension=cast(str | None, value.get("extension")),
            size_bytes=int(value["size_bytes"]),
            declared_media_type=cast(str | None, value.get("declared_media_type")),
            detected_media_type=cast(str | None, value.get("detected_media_type")),
            checksum=Checksum(
                status=ChecksumStatus(str(checksum["status"])),
                algorithm=cast(str | None, checksum.get("algorithm")),
                value=cast(str | None, checksum.get("value")),
            ),
            validation_status=ValidationStatus(str(value["validation_status"])),
            pdf=PdfProperties(
                format_version=cast(str | None, pdf.get("format_version")),
                page_count=cast(int | None, pdf.get("page_count")),
                encrypted=bool(pdf["encrypted"]),
                corrupted=bool(pdf["corrupted"]),
                title=cast(str | None, pdf.get("title")),
                author=cast(str | None, pdf.get("author")),
            ),
            source_properties=FileSourceProperties(
                last_modified=(datetime.fromisoformat(last_modified) if last_modified else None),
                etag=cast(str | None, source.get("etag")),
                storage_version_id=cast(str | None, source.get("storage_version_id")),
            ),
        )
    return CanonicalMetadata(
        asset_type=AssetType(str(value["asset_type"])),
        identity=cast(
            ExternalIdentity,
            _identity(cast(dict[str, Any], value["external_identity"])),
        ),
        object_comment=cast(str | None, value.get("object_comment")),
        fields=tuple(_field(item) for item in value["fields"]),
        relationships=tuple(_relationship(item) for item in value["relationships"]),
    )


def _metadata_from_model(row: MetadataVersionModel) -> MetadataVersion:
    return MetadataVersion(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        asset_id=row.asset_id,
        version_number=row.version_number,
        fingerprint=row.fingerprint,
        predecessor_version_id=row.predecessor_version_id,
        creating_run_id=row.creating_run_id,
        canonical_metadata=_canonical_metadata(row.canonical_metadata),
        structured_diff=tuple(
            MetadataDiff(
                change_type=ChangeType(str(item["change_type"])),
                subject=str(item["subject"]),
                before=item.get("before"),
                after=item.get("after"),
            )
            for item in row.structured_diff
        ),
        observed_at=row.observed_at,
        created_at=row.created_at,
        fingerprint_algorithm=row.fingerprint_algorithm,
    )


def _canonical_dict(metadata: CanonicalMetadataLike) -> dict[str, Any]:
    if isinstance(metadata, CanonicalCapabilityMetadata):
        return {
            "metadata_kind": metadata.asset_type.value,
            "identity": _identity_dict(metadata.identity),
            "display_name": metadata.display_name,
            "metadata": metadata.metadata,
            "provenance": metadata.provenance,
        }
    if isinstance(metadata, CanonicalFileMetadata):
        return {
            "metadata_kind": AssetType.PDF_DOCUMENT.value,
            "identity": {
                "identity_kind": "FILE",
                "relative_path": metadata.identity.relative_path,
            },
            "display_name": metadata.display_name,
            "extension": metadata.extension,
            "size_bytes": metadata.size_bytes,
            "declared_media_type": metadata.declared_media_type,
            "detected_media_type": metadata.detected_media_type,
            "checksum": {
                "status": metadata.checksum.status.value,
                "algorithm": metadata.checksum.algorithm,
                "value": metadata.checksum.value,
            },
            "validation_status": metadata.validation_status.value,
            "pdf": asdict(metadata.pdf),
            "source_properties": {
                "last_modified": (
                    metadata.source_properties.last_modified.isoformat()
                    if metadata.source_properties.last_modified is not None
                    else None
                ),
                "etag": metadata.source_properties.etag,
                "storage_version_id": metadata.source_properties.storage_version_id,
            },
        }
    return {
        "asset_type": metadata.asset_type.value,
        "external_identity": asdict(metadata.identity),
        "object_comment": metadata.object_comment,
        "fields": [
            {
                **asdict(field),
                "canonical_datatype": field.canonical_datatype.value,
            }
            for field in metadata.fields
        ],
        "relationships": [
            {
                **asdict(relationship),
                "relationship_type": relationship.relationship_type.value,
                "resolution_status": relationship.resolution_status.value,
                "target_asset_id": (
                    str(relationship.target_asset_id)
                    if relationship.target_asset_id is not None
                    else None
                ),
            }
            for relationship in metadata.relationships
        ],
    }


def _metadata_model(version: MetadataVersion) -> MetadataVersionModel:
    return MetadataVersionModel(
        id=version.id,
        tenant_id=version.tenant_id,
        source_id=version.source_id,
        asset_id=version.asset_id,
        version_number=version.version_number,
        fingerprint=version.fingerprint,
        fingerprint_algorithm=version.fingerprint_algorithm,
        predecessor_version_id=version.predecessor_version_id,
        creating_run_id=version.creating_run_id,
        canonical_metadata=_canonical_dict(version.canonical_metadata),
        structured_diff=[
            {
                "change_type": item.change_type.value,
                "subject": item.subject,
                "before": item.before,
                "after": item.after,
            }
            for item in version.structured_diff
        ],
        observed_at=version.observed_at,
        created_at=version.created_at,
    )


def _asset_from_model(row: DataAssetModel) -> DataAsset:
    return DataAsset(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        external_identity=_identity(row.external_identity),
        external_identity_fingerprint=row.external_identity_fingerprint,
        display_name=row.display_name,
        asset_type=AssetType(row.asset_type),
        observation_status=ObservationStatus(row.observation_status),
        current_metadata_version_id=row.current_metadata_version_id,
        current_version_number=row.current_version_number,
        current_fingerprint=row.current_fingerprint,
        first_seen_at=row.first_seen_at,
        last_observed_at=row.last_observed_at,
        last_observed_run_id=row.last_observed_run_id,
        row_version=row.row_version,
        current_validation_status=(
            ValidationStatus(row.current_validation_status)
            if row.current_validation_status is not None
            else None
        ),
        observation_status_run_id=row.observation_status_run_id,
        observation_status_changed_at=row.observation_status_changed_at,
        consecutive_missing_count=row.consecutive_missing_count,
        current_tool_risk=(
            ToolRiskClassification(row.current_tool_risk)
            if row.current_tool_risk is not None
            else None
        ),
        current_execution_policy=(
            ToolExecutionPolicy(row.current_execution_policy)
            if row.current_execution_policy is not None
            else None
        ),
    )


def _asset_model(asset: DataAsset) -> DataAssetModel:
    return DataAssetModel(
        id=asset.id,
        tenant_id=asset.tenant_id,
        source_id=asset.source_id,
        external_identity=_identity_dict(asset.external_identity),
        external_identity_fingerprint=asset.external_identity_fingerprint,
        display_name=asset.display_name,
        asset_type=asset.asset_type.value,
        observation_status=asset.observation_status.value,
        current_metadata_version_id=asset.current_metadata_version_id,
        current_version_number=asset.current_version_number,
        current_fingerprint=asset.current_fingerprint,
        first_seen_at=asset.first_seen_at,
        last_observed_at=asset.last_observed_at,
        last_observed_run_id=asset.last_observed_run_id,
        row_version=asset.row_version,
        current_validation_status=(
            asset.current_validation_status.value
            if asset.current_validation_status is not None
            else None
        ),
        observation_status_run_id=asset.observation_status_run_id,
        observation_status_changed_at=asset.observation_status_changed_at,
        consecutive_missing_count=asset.consecutive_missing_count,
        current_tool_risk=(
            asset.current_tool_risk.value if asset.current_tool_risk is not None else None
        ),
        current_execution_policy=(
            asset.current_execution_policy.value
            if asset.current_execution_policy is not None
            else None
        ),
    )


def _apply_asset(row: DataAssetModel, asset: DataAsset) -> None:
    row.external_identity = _identity_dict(asset.external_identity)
    row.external_identity_fingerprint = asset.external_identity_fingerprint
    row.display_name = asset.display_name
    row.asset_type = asset.asset_type.value
    row.observation_status = asset.observation_status.value
    row.current_metadata_version_id = asset.current_metadata_version_id
    row.current_version_number = asset.current_version_number
    row.current_fingerprint = asset.current_fingerprint
    row.first_seen_at = asset.first_seen_at
    row.last_observed_at = asset.last_observed_at
    row.last_observed_run_id = asset.last_observed_run_id
    row.row_version = asset.row_version
    row.current_validation_status = (
        asset.current_validation_status.value
        if asset.current_validation_status is not None
        else None
    )
    row.observation_status_run_id = asset.observation_status_run_id or asset.last_observed_run_id
    row.observation_status_changed_at = (
        asset.observation_status_changed_at or asset.last_observed_at
    )
    row.consecutive_missing_count = asset.consecutive_missing_count
    row.current_tool_risk = (
        asset.current_tool_risk.value if asset.current_tool_risk is not None else None
    )
    row.current_execution_policy = (
        asset.current_execution_policy.value if asset.current_execution_policy is not None else None
    )


def _issue_from_model(row: AssetIssueModel) -> AssetIssue:
    subject = (
        None
        if row.subject_kind == "DOCUMENT"
        and row.subject_reference == row.canonical_path
        and row.subject_fingerprint == row.path_fingerprint
        and row.document_location is None
        else IssueSubject(
            kind=row.subject_kind,
            reference=row.subject_reference,
            fingerprint=row.subject_fingerprint,
            document_location=row.document_location,
        )
    )
    return AssetIssue(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        run_id=row.run_id,
        asset_id=row.asset_id,
        metadata_version_id=row.metadata_version_id,
        canonical_path=row.canonical_path,
        path_fingerprint=row.path_fingerprint,
        code=IssueCode(row.code),
        severity=IssueSeverity(row.severity),
        safe_message=row.safe_message,
        retryable=row.retryable,
        occurred_at=row.occurred_at,
        subject=subject,
    )


def _issue_model(issue: AssetIssue) -> AssetIssueModel:
    subject = issue.subject or IssueSubject(
        kind="DOCUMENT",
        reference=issue.canonical_path,
        fingerprint=issue.path_fingerprint,
    )
    return AssetIssueModel(
        id=issue.id,
        tenant_id=issue.tenant_id,
        source_id=issue.source_id,
        run_id=issue.run_id,
        asset_id=issue.asset_id,
        metadata_version_id=issue.metadata_version_id,
        canonical_path=issue.canonical_path,
        path_fingerprint=issue.path_fingerprint,
        subject_kind=subject.kind,
        subject_reference=subject.reference,
        subject_fingerprint=subject.fingerprint,
        document_location=subject.document_location,
        code=issue.code.value,
        severity=issue.severity.value,
        safe_message=issue.safe_message,
        retryable=issue.retryable,
        occurred_at=issue.occurred_at,
    )


def _document_index_model(index: DocumentIndex) -> DocumentIndexModel:
    return DocumentIndexModel(
        tenant_id=index.tenant_id,
        document_asset_id=index.document_asset_id,
        source_id=index.source_id,
        document_role=index.document_role.value,
        state=index.state.value,
        current_document_version_id=index.current_document_version_id,
        current_index_snapshot_id=index.current_index_snapshot_id,
        last_index_run_id=index.last_index_run_id,
        updated_at=index.updated_at,
    )


def _document_index_from_model(row: DocumentIndexModel) -> DocumentIndex:
    return DocumentIndex(
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        document_asset_id=row.document_asset_id,
        document_role=DocumentRole(row.document_role),
        state=DocumentIndexState(row.state),
        current_document_version_id=row.current_document_version_id,
        current_index_snapshot_id=row.current_index_snapshot_id,
        last_index_run_id=row.last_index_run_id,
        updated_at=row.updated_at,
    )


def _document_version_model(version: DocumentVersion) -> DocumentVersionModel:
    return DocumentVersionModel(
        id=version.id,
        tenant_id=version.tenant_id,
        document_asset_id=version.document_asset_id,
        source_id=version.source_id,
        asset_version_number=version.asset_version_number,
        content_checksum=version.content_checksum,
        mime_type=version.mime_type,
        indexing_policy_version=version.indexing_policy_version,
        parser_profile=version.parser_profile,
        created_at=version.created_at,
    )


def _index_snapshot_from_model(row: IndexSnapshotModel) -> IndexSnapshot:
    return IndexSnapshot(
        id=row.id,
        tenant_id=row.tenant_id,
        document_version_id=row.document_version_id,
        state=IndexSnapshotState(row.state),
        chunk_count=row.chunk_count,
        warning_count=row.warning_count,
        lexical_profile=row.lexical_profile,
        semantic_profile=row.semantic_profile,
        published_at=row.published_at,
        created_at=row.created_at,
    )


def _document_version_from_model(row: DocumentVersionModel) -> DocumentVersion:
    return DocumentVersion(
        id=row.id,
        tenant_id=row.tenant_id,
        document_asset_id=row.document_asset_id,
        source_id=row.source_id,
        asset_version_number=row.asset_version_number,
        content_checksum=row.content_checksum,
        mime_type=row.mime_type,
        indexing_policy_version=row.indexing_policy_version,
        parser_profile=row.parser_profile,
        created_at=row.created_at,
    )


def _index_snapshot_model(snapshot: IndexSnapshot) -> IndexSnapshotModel:
    return IndexSnapshotModel(
        id=snapshot.id,
        tenant_id=snapshot.tenant_id,
        document_version_id=snapshot.document_version_id,
        state=snapshot.state.value,
        chunk_count=snapshot.chunk_count,
        warning_count=snapshot.warning_count,
        lexical_profile=snapshot.lexical_profile,
        semantic_profile=snapshot.semantic_profile,
        published_at=snapshot.published_at,
        created_at=snapshot.created_at,
    )


def _document_chunk_model(chunk: DocumentChunk) -> DocumentChunkModel:
    return DocumentChunkModel(
        id=chunk.id,
        tenant_id=chunk.tenant_id,
        document_version_id=chunk.document_version_id,
        source_asset_id=chunk.source_asset_id,
        source_asset_version=chunk.source_asset_version,
        snapshot_id=chunk.snapshot_id,
        fingerprint=chunk.fingerprint,
        position=chunk.position,
        heading_path=list(chunk.heading_path),
        location=dict(chunk.location),
        text=chunk.text,
        content_checksum=chunk.content_checksum,
        parser_profile=chunk.parser_profile,
        chunker_profile=chunk.chunker_profile,
        state=chunk.state.value,
        exact_terms=list(chunk.exact_terms),
        search_vector=None,
    )


def _document_chunk_from_model(row: DocumentChunkModel) -> DocumentChunk:
    return DocumentChunk(
        id=row.id,
        fingerprint=row.fingerprint,
        tenant_id=row.tenant_id,
        document_version_id=row.document_version_id,
        source_asset_id=row.source_asset_id,
        source_asset_version=row.source_asset_version,
        snapshot_id=row.snapshot_id,
        position=row.position,
        heading_path=tuple(row.heading_path),
        location=dict(row.location),
        text=row.text,
        content_checksum=row.content_checksum,
        parser_profile=row.parser_profile,
        chunker_profile=row.chunker_profile,
        state=ChunkLifecycleState(row.state),
        exact_terms=tuple(row.exact_terms),
    )


@dataclass(slots=True)
class SqlCatalogUnitOfWork:
    """Concrete operations scoped to one SQLAlchemy transaction."""

    session: Session

    def add_registration(
        self,
        source: RegisteredSource,
        configuration: SourceConfigurationLike,
        scope: DiscoveryScopeLike,
    ) -> None:
        self.session.add(_source_model(source))
        self.session.flush()
        self.session.add_all((_configuration_model(configuration), _scope_model(scope)))

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        row = self.session.scalar(
            select(RegisteredSourceModel).where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.id == source_id,
            )
        )
        return _source_from_model(row) if row is not None else None

    def find_source_by_name(self, tenant_id: str, normalized_name: str) -> RegisteredSource | None:
        row = self.session.scalar(
            select(RegisteredSourceModel).where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.normalized_name == normalized_name,
            )
        )
        return _source_from_model(row) if row is not None else None

    def find_source_by_endpoint(
        self, tenant_id: str, endpoint_fingerprint: str
    ) -> RegisteredSource | None:
        row = self.session.scalar(
            select(RegisteredSourceModel).where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.logical_endpoint_fingerprint == endpoint_fingerprint,
            )
        )
        return _source_from_model(row) if row is not None else None

    def lock_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        statement: Select[tuple[RegisteredSourceModel]] = (
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.id == source_id,
            )
            .with_for_update()
        )
        row = self.session.scalar(statement)
        return _source_from_model(row) if row is not None else None

    def list_sources(self, tenant_id: str) -> Sequence[RegisteredSource]:
        rows = self.session.scalars(
            select(RegisteredSourceModel)
            .where(RegisteredSourceModel.tenant_id == tenant_id)
            .order_by(RegisteredSourceModel.display_name, RegisteredSourceModel.id)
        )
        return tuple(_source_from_model(row) for row in rows)

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfigurationLike | None:
        row = self.session.scalar(
            select(SourceConfigurationModel).where(
                SourceConfigurationModel.tenant_id == tenant_id,
                SourceConfigurationModel.source_id == source_id,
                SourceConfigurationModel.version_number == version,
            )
        )
        return _configuration_from_model(row) if row is not None else None

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScopeLike | None:
        row = self.session.scalar(
            select(DiscoveryScopeModel).where(
                DiscoveryScopeModel.tenant_id == tenant_id,
                DiscoveryScopeModel.source_id == source_id,
                DiscoveryScopeModel.version_number == version,
            )
        )
        return _scope_from_model(row) if row is not None else None

    def add_configuration(
        self, source: RegisteredSource, configuration: SourceConfigurationLike
    ) -> None:
        row = self.session.scalar(
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == source.tenant_id,
                RegisteredSourceModel.id == source.id,
            )
            .with_for_update()
        )
        if row is None:
            raise ConflictError("Source changed while configuration was updated")
        _apply_source(row, source)
        self.session.add(_configuration_model(configuration))

    def add_scope(self, source: RegisteredSource, scope: DiscoveryScopeLike) -> None:
        row = self.session.scalar(
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == source.tenant_id,
                RegisteredSourceModel.id == source.id,
            )
            .with_for_update()
        )
        if row is None:
            raise ConflictError("Source changed while discovery scope was updated")
        _apply_source(row, source)
        self.session.add(_scope_model(scope))

    def add_asset_issues(self, issues: Sequence[AssetIssue]) -> None:
        if not issues:
            return
        issue_ids = tuple(issue.id for issue in issues)
        existing_ids = set(
            self.session.scalars(
                select(AssetIssueModel.id).where(AssetIssueModel.id.in_(issue_ids))
            )
        )
        pending = tuple(_issue_model(issue) for issue in issues if issue.id not in existing_ids)
        if pending:
            self.session.add_all(pending)

    def list_asset_issues(
        self,
        tenant_id: str,
        *,
        source_id: UUID | None = None,
        run_id: UUID | None = None,
        asset_id: UUID | None = None,
    ) -> Sequence[AssetIssue]:
        statement = select(AssetIssueModel).where(AssetIssueModel.tenant_id == tenant_id)
        if source_id is not None:
            statement = statement.where(AssetIssueModel.source_id == source_id)
        if run_id is not None:
            statement = statement.where(AssetIssueModel.run_id == run_id)
        if asset_id is not None:
            statement = statement.where(AssetIssueModel.asset_id == asset_id)
        rows = self.session.scalars(
            statement.order_by(AssetIssueModel.occurred_at.desc(), AssetIssueModel.id)
        )
        return tuple(_issue_from_model(row) for row in rows)

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        self.session.add(_run_model(run))
        self.session.flush()
        self.session.add(_request_model(request))

    def add_operation_request(self, request: OperationRequest) -> None:
        self.session.add(_request_model(request))

    def get_operation_request(
        self,
        tenant_id: str,
        source_id: UUID,
        operation_type: OperationType,
        idempotency_key: str,
    ) -> OperationRequest | None:
        row = self.session.scalar(
            select(OperationRequestModel).where(
                OperationRequestModel.tenant_id == tenant_id,
                OperationRequestModel.source_id == source_id,
                OperationRequestModel.operation_type == operation_type.value,
                OperationRequestModel.idempotency_key == idempotency_key,
            )
        )
        return _request_from_model(row) if row is not None else None

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None:
        row = self.session.scalar(
            select(OperationRunModel).where(
                OperationRunModel.tenant_id == tenant_id,
                OperationRunModel.id == run_id,
            )
        )
        return _run_from_model(row) if row is not None else None

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None:
        row = self.session.scalar(
            select(OperationRunModel).where(
                OperationRunModel.tenant_id == tenant_id,
                OperationRunModel.source_id == source_id,
                OperationRunModel.operation_type == operation_type.value,
                OperationRunModel.state.in_(("queued", "starting", "running", "cancel_requested")),
            )
        )
        return _run_from_model(row) if row is not None else None

    def _locked_run(self, tenant_id: str, run_id: UUID) -> OperationRunModel | None:
        return self.session.scalar(
            select(OperationRunModel)
            .where(
                OperationRunModel.tenant_id == tenant_id,
                OperationRunModel.id == run_id,
            )
            .with_for_update()
        )

    def record_dispatch(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        confirmed: bool,
        attempts: int,
        now: datetime,
    ) -> OperationRun:
        row = self._locked_run(tenant_id, run_id)
        if row is None:
            raise ConflictError("Operation disappeared before dispatch was recorded")
        current = _run_from_model(row)
        dispatched = current.with_dispatch(confirmed=confirmed, attempts=attempts, now=now)
        if current.state is OperationState.RUNNING:
            # A fast worker can claim the run before send_task returns to the API.
            # Dispatch bookkeeping is orthogonal to that execution claim and must
            # not invalidate the worker's row-version CAS.
            dispatched = replace(dispatched, row_version=current.row_version)
        _apply_run(row, dispatched)
        return dispatched

    def claim_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        source_id: UUID,
        operation_type: OperationType,
        request_fingerprint: str,
        execution_token: UUID,
        now: datetime,
        max_attempts: int,
    ) -> OperationClaim:
        row = self._locked_run(tenant_id, run_id)
        if row is None:
            return OperationClaim("missing", None)
        run = _run_from_model(row)
        if (
            run.source_id != source_id
            or run.operation_type is not operation_type
            or run.request_fingerprint != request_fingerprint
        ):
            return OperationClaim("conflict", run)
        if run.terminal:
            return OperationClaim("terminal", run)
        if run.state is OperationState.CANCEL_REQUESTED:
            cancelled = run.cancel(now=now)
            _apply_run(row, cancelled)
            return OperationClaim("terminal", cancelled)
        if now >= run.deadline_at:
            failed = run.fail(
                code="DEPENDENCY_UNAVAILABLE",
                message="Operation deadline was exceeded",
                retryable=False,
                now=now,
            )
            _apply_run(row, failed)
            return OperationClaim("expired", failed)
        if run.state is OperationState.QUEUED:
            run = run.begin_starting(now=now)
        if (
            run.state is OperationState.RUNNING
            and run.started_at is not None
            and (now - run.started_at) < _OPERATION_CLAIM_LEASE
        ):
            return OperationClaim("duplicate", run)
        if run.execution_attempt_count >= max_attempts:
            failed = run.fail(
                code="DEPENDENCY_UNAVAILABLE",
                message="Operation retry budget was exhausted",
                retryable=False,
                now=now,
            )
            _apply_run(row, failed)
            return OperationClaim("exhausted", failed)
        if run.state is OperationState.RUNNING:
            run = replace(
                run,
                state=OperationState.QUEUED,
                execution_token=None,
                started_at=None,
                updated_at=now,
                row_version=run.row_version + 1,
            )
        claimed = run.start(execution_token=execution_token, now=now)
        _apply_run(row, claimed)
        return OperationClaim("claimed", claimed)

    def request_cancel_operation(
        self, tenant_id: str, run_id: UUID, *, now: datetime
    ) -> OperationRun | None:
        row = self._locked_run(tenant_id, run_id)
        if row is None:
            return None
        run = _run_from_model(row)
        if run.terminal or run.state is OperationState.CANCEL_REQUESTED:
            return run
        updated = run.request_cancel(now=now)
        _apply_run(row, updated)
        return updated

    def requeue_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool:
        row = self._locked_run(tenant_id, run_id)
        if row is None:
            return False
        run = _run_from_model(row)
        if (
            run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        queued = replace(
            run,
            state=OperationState.QUEUED,
            execution_token=None,
            started_at=None,
            updated_at=now,
            row_version=run.row_version + 1,
        )
        _apply_run(row, queued)
        return True

    def _complete_connection(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object] | None,
        code: str | None,
        message: str | None,
        retryable: bool | None,
        now: datetime,
    ) -> bool:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return False
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.CONNECTION_TEST
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        if result is not None:
            terminal = run.succeed(result, now=now)
            succeeded = True
        else:
            if code is None or message is None or retryable is None:
                raise ValueError("connection failure output is incomplete")
            terminal = run.fail(code=code, message=message, retryable=retryable, now=now)
            succeeded = False
        source_row = self.session.scalar(
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.id == run.source_id,
            )
            .with_for_update()
        )
        if source_row is None:
            return False
        source = _source_from_model(source_row)
        updated = source.with_connection_result(
            configuration_version=run.configuration_version,
            run_id=run.id,
            succeeded=succeeded,
            now=now,
        )
        _apply_run(run_row, terminal)
        if updated is not source:
            _apply_source(source_row, updated)
        return True

    def complete_connection_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool:
        return self._complete_connection(
            tenant_id,
            run_id,
            execution_token=execution_token,
            expected_row_version=expected_row_version,
            result=result,
            code=None,
            message=None,
            retryable=None,
            now=now,
        )

    def complete_connection_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        return self._complete_connection(
            tenant_id,
            run_id,
            execution_token=execution_token,
            expected_row_version=expected_row_version,
            result=None,
            code=code,
            message=message,
            retryable=retryable,
            now=now,
        )

    def complete_index_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool:
        return self._complete_index_run(
            tenant_id,
            run_id,
            execution_token=execution_token,
            expected_row_version=expected_row_version,
            result=result,
            code=None,
            message=None,
            retryable=None,
            now=now,
        )

    def complete_index_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        return self._complete_index_run(
            tenant_id,
            run_id,
            execution_token=execution_token,
            expected_row_version=expected_row_version,
            result=None,
            code=code,
            message=message,
            retryable=retryable,
            now=now,
        )

    def _complete_index_run(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object] | None,
        code: str | None,
        message: str | None,
        retryable: bool | None,
        now: datetime,
    ) -> bool:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return False
        run = _run_from_model(run_row)
        if (
            run.operation_type not in {OperationType.INDEX_DOCUMENT, OperationType.CLASSIFY_ASSET}
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        if result is not None:
            terminal = run.succeed(result, now=now)
        else:
            if code is None or message is None or retryable is None:
                raise ValueError("unscoped operation failure output is incomplete")
            terminal = run.fail(code=code, message=message, retryable=retryable, now=now)
        _apply_run(run_row, terminal)
        return True

    def publish_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        candidates: Sequence[CanonicalAssetCandidate],
        now: datetime,
    ) -> OperationRun | None:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return None
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return None
        source_row = self.session.scalar(
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.id == run.source_id,
            )
            .with_for_update()
        )
        if source_row is None:
            return None
        if len({candidate.asset_id for candidate in candidates}) != len(candidates) or any(
            candidate.tenant_id != tenant_id or candidate.source_id != run.source_id
            for candidate in candidates
        ):
            raise ConflictError("Discovery candidates do not belong to the operation")
        existing = tuple(
            self.session.scalars(
                select(DataAssetModel)
                .where(
                    DataAssetModel.tenant_id == tenant_id,
                    DataAssetModel.source_id == run.source_id,
                )
                .with_for_update()
            )
        )
        existing_by_id = {row.id: row for row in existing}
        candidate_ids = {candidate.asset_id for candidate in candidates}
        new_assets: list[DataAsset] = []
        new_versions: list[MetadataVersion] = []
        changed_count = 0
        unchanged_count = 0
        for candidate in candidates:
            asset_row = existing_by_id.get(candidate.asset_id)
            if asset_row is None:
                version_id = uuid4()
                new_versions.append(
                    MetadataVersion(
                        id=version_id,
                        tenant_id=tenant_id,
                        source_id=run.source_id,
                        asset_id=candidate.asset_id,
                        version_number=1,
                        fingerprint=candidate.fingerprint,
                        predecessor_version_id=None,
                        creating_run_id=run.id,
                        canonical_metadata=candidate.metadata,
                        structured_diff=(),
                        observed_at=now,
                        created_at=now,
                    )
                )
                new_assets.append(
                    DataAsset(
                        id=candidate.asset_id,
                        tenant_id=tenant_id,
                        source_id=run.source_id,
                        external_identity=candidate.metadata.identity,
                        external_identity_fingerprint=candidate.external_identity_fingerprint,
                        display_name=candidate.metadata.identity.object_name,
                        asset_type=candidate.metadata.asset_type,
                        observation_status=ObservationStatus.ACTIVE,
                        current_metadata_version_id=version_id,
                        current_version_number=1,
                        current_fingerprint=candidate.fingerprint,
                        first_seen_at=now,
                        last_observed_at=now,
                        last_observed_run_id=run.id,
                        row_version=1,
                        observation_status_run_id=run.id,
                        observation_status_changed_at=now,
                    )
                )
                changed_count += 1
                continue

            asset = _asset_from_model(asset_row)
            if (
                asset.external_identity_fingerprint != candidate.external_identity_fingerprint
                or asset.external_identity != candidate.metadata.identity
            ):
                raise ConflictError("Discovery candidate conflicts with stable asset identity")
            if asset.current_fingerprint == candidate.fingerprint:
                observed = replace(
                    asset,
                    observation_status=ObservationStatus.ACTIVE,
                    last_observed_at=now,
                    last_observed_run_id=run.id,
                    observation_status_run_id=(
                        run.id
                        if asset.observation_status is ObservationStatus.NOT_OBSERVED
                        else asset.observation_status_run_id
                    ),
                    observation_status_changed_at=(
                        now
                        if asset.observation_status is ObservationStatus.NOT_OBSERVED
                        else asset.observation_status_changed_at
                    ),
                    row_version=asset.row_version + 1,
                )
                _apply_asset(asset_row, observed)
                unchanged_count += 1
                continue

            previous_row = self.session.scalar(
                select(MetadataVersionModel).where(
                    MetadataVersionModel.tenant_id == tenant_id,
                    MetadataVersionModel.source_id == run.source_id,
                    MetadataVersionModel.asset_id == asset.id,
                    MetadataVersionModel.id == asset.current_metadata_version_id,
                )
            )
            if previous_row is None:
                raise ConflictError("Current metadata version is missing")
            previous = _metadata_from_model(previous_row)
            if not isinstance(previous.canonical_metadata, CanonicalMetadata):
                raise ConflictError("Current relational metadata has incompatible shape")
            next_version_id = uuid4()
            new_versions.append(
                MetadataVersion(
                    id=next_version_id,
                    tenant_id=tenant_id,
                    source_id=run.source_id,
                    asset_id=asset.id,
                    version_number=asset.current_version_number + 1,
                    fingerprint=candidate.fingerprint,
                    predecessor_version_id=previous.id,
                    creating_run_id=run.id,
                    canonical_metadata=candidate.metadata,
                    structured_diff=diff_canonical_metadata(
                        previous.canonical_metadata,
                        candidate.metadata,
                    ),
                    observed_at=now,
                    created_at=now,
                )
            )
            changed = replace(
                asset,
                display_name=candidate.metadata.identity.object_name,
                asset_type=candidate.metadata.asset_type,
                observation_status=ObservationStatus.ACTIVE,
                current_metadata_version_id=next_version_id,
                current_version_number=asset.current_version_number + 1,
                current_fingerprint=candidate.fingerprint,
                last_observed_at=now,
                last_observed_run_id=run.id,
                observation_status_run_id=(
                    run.id
                    if asset.observation_status is ObservationStatus.NOT_OBSERVED
                    else asset.observation_status_run_id
                ),
                observation_status_changed_at=(
                    now
                    if asset.observation_status is ObservationStatus.NOT_OBSERVED
                    else asset.observation_status_changed_at
                ),
                row_version=asset.row_version + 1,
            )
            _apply_asset(asset_row, changed)
            changed_count += 1

        not_observed_count = 0
        missing_rows = tuple(row for row in existing if row.id not in candidate_ids)
        if missing_rows:
            if run.scope_version is None:
                raise ConflictError("Discovery operation has no pinned scope")
            scope_row = self.session.scalar(
                select(DiscoveryScopeModel).where(
                    DiscoveryScopeModel.tenant_id == tenant_id,
                    DiscoveryScopeModel.source_id == run.source_id,
                    DiscoveryScopeModel.version_number == run.scope_version,
                )
            )
            if scope_row is None:
                raise ConflictError("Pinned discovery scope is missing")
            scope = _scope_from_model(scope_row)
            if not isinstance(scope, DiscoveryScope):
                raise ConflictError("Pinned relational discovery scope has incompatible shape")
            for asset_row in missing_rows:
                asset = _asset_from_model(asset_row)
                if not isinstance(asset.external_identity, ExternalIdentity):
                    continue
                if not scope.includes(
                    asset.external_identity.schema_name,
                    asset.external_identity.object_name,
                    ObjectType(asset.asset_type.value),
                ):
                    continue
                not_observed_count += 1
                if asset.observation_status is ObservationStatus.ACTIVE:
                    _apply_asset(
                        asset_row,
                        replace(
                            asset,
                            observation_status=ObservationStatus.NOT_OBSERVED,
                            observation_status_run_id=run.id,
                            observation_status_changed_at=now,
                            row_version=asset.row_version + 1,
                        ),
                    )

        if new_assets:
            self.session.add_all(tuple(_asset_model(asset) for asset in new_assets))
            self.session.flush()
        if new_versions:
            self.session.add_all(tuple(_metadata_model(version) for version in new_versions))
        source = _source_from_model(source_row).with_discovery_result(run_id=run.id, now=now)
        terminal = run.succeed(
            {
                "asset_count": len(candidates),
                "changed_count": changed_count,
                "unchanged_count": unchanged_count,
                "not_observed_count": not_observed_count,
            },
            now=now,
        )
        _apply_source(source_row, source)
        _apply_run(run_row, terminal)
        return terminal

    def complete_discovery_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return False
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        terminal = run.fail(
            code=code,
            message=message,
            retryable=retryable,
            now=now,
        )
        _apply_run(run_row, terminal)
        return True

    def complete_discovery_timeout(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return False
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        _apply_run(run_row, run.timeout(now=now))
        return True

    def complete_discovery_partial(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> OperationRun | None:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return None
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return None
        terminal = run.partial(result, now=now)
        _apply_run(run_row, terminal)
        return terminal

    def publish_file_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        snapshot: CompleteDiscoverySnapshot,
        now: datetime,
    ) -> OperationRun | None:
        """Atomically classify and publish one complete PDF snapshot."""
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return None
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return None
        source_row = self.session.scalar(
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.id == run.source_id,
            )
            .with_for_update()
        )
        if (
            source_row is None
            or snapshot.source_type is not SourceType.PDF_COLLECTION
            or snapshot.configuration_version != run.configuration_version
            or snapshot.scope_version != run.scope_version
        ):
            raise ConflictError("PDF discovery snapshot does not match the operation")
        candidates = tuple(snapshot.candidates)
        if any(
            not isinstance(candidate, CanonicalFileAssetCandidate)
            or candidate.tenant_id != tenant_id
            or candidate.source_id != run.source_id
            for candidate in candidates
        ):
            raise ConflictError("PDF candidates do not belong to the operation")
        existing = tuple(
            self.session.scalars(
                select(DataAssetModel)
                .where(
                    DataAssetModel.tenant_id == tenant_id,
                    DataAssetModel.source_id == run.source_id,
                )
                .with_for_update()
            )
        )
        existing_by_id = {row.id: row for row in existing}
        existing_by_fingerprint = {row.external_identity_fingerprint: row for row in existing}
        existing_ids = set(existing_by_id)
        candidate_ids = {candidate.asset_id for candidate in candidates}
        for issue in snapshot.issues:
            if (
                issue.tenant_id != tenant_id
                or issue.source_id != run.source_id
                or issue.run_id != run.id
                or issue.path_fingerprint
                != external_identity_fingerprint(FileExternalIdentity(issue.canonical_path))
                or (
                    issue.asset_id is not None
                    and issue.asset_id not in candidate_ids
                    and issue.asset_id not in existing_ids
                )
            ):
                raise ConflictError("PDF issue does not belong to the operation snapshot")
        new_assets: list[DataAsset] = []
        new_versions: list[MetadataVersion] = []
        version_ids_by_asset: dict[UUID, UUID] = {}
        added_count = 0
        unchanged_count = 0
        changed_count = 0
        reactivated_count = 0
        inconclusive_count = len(
            snapshot.inconclusive_identity_fingerprints & existing_by_fingerprint.keys()
        )
        for raw_candidate in candidates:
            candidate = cast(CanonicalFileAssetCandidate, raw_candidate)
            asset_row = existing_by_id.get(candidate.asset_id)
            if asset_row is not None:
                existing_asset = _asset_from_model(asset_row)
                if (
                    existing_asset.asset_type is not AssetType.PDF_DOCUMENT
                    or existing_asset.external_identity != candidate.metadata.identity
                    or existing_asset.external_identity_fingerprint
                    != candidate.external_identity_fingerprint
                ):
                    raise ConflictError("PDF candidate conflicts with stable asset identity")
                if (
                    candidate.external_identity_fingerprint
                    in snapshot.inconclusive_identity_fingerprints
                ):
                    version_ids_by_asset[candidate.asset_id] = (
                        existing_asset.current_metadata_version_id
                    )
                    continue
                was_missing = existing_asset.observation_status is ObservationStatus.NOT_OBSERVED
                if existing_asset.current_fingerprint == candidate.fingerprint:
                    observed = replace(
                        existing_asset,
                        display_name=candidate.metadata.display_name,
                        observation_status=ObservationStatus.ACTIVE,
                        last_observed_at=snapshot.completed_at,
                        last_observed_run_id=run.id,
                        current_validation_status=candidate.metadata.validation_status,
                        observation_status_run_id=(
                            run.id if was_missing else existing_asset.observation_status_run_id
                        ),
                        observation_status_changed_at=(
                            snapshot.completed_at
                            if was_missing
                            else existing_asset.observation_status_changed_at
                        ),
                        row_version=existing_asset.row_version + 1,
                    )
                    _apply_asset(asset_row, observed)
                    version_ids_by_asset[candidate.asset_id] = (
                        existing_asset.current_metadata_version_id
                    )
                    if was_missing:
                        reactivated_count += 1
                    else:
                        unchanged_count += 1
                    continue

                previous_row = self.session.scalar(
                    select(MetadataVersionModel).where(
                        MetadataVersionModel.tenant_id == tenant_id,
                        MetadataVersionModel.source_id == run.source_id,
                        MetadataVersionModel.asset_id == existing_asset.id,
                        MetadataVersionModel.id == existing_asset.current_metadata_version_id,
                    )
                )
                if previous_row is None:
                    raise ConflictError("Current PDF metadata version is missing")
                previous = _metadata_from_model(previous_row)
                if not isinstance(previous.canonical_metadata, CanonicalFileMetadata):
                    raise ConflictError("Current PDF metadata has incompatible shape")
                next_version_id = uuid4()
                version_ids_by_asset[candidate.asset_id] = next_version_id
                new_versions.append(
                    MetadataVersion(
                        id=next_version_id,
                        tenant_id=tenant_id,
                        source_id=run.source_id,
                        asset_id=candidate.asset_id,
                        version_number=existing_asset.current_version_number + 1,
                        fingerprint=candidate.fingerprint,
                        predecessor_version_id=previous.id,
                        creating_run_id=run.id,
                        canonical_metadata=candidate.metadata,
                        structured_diff=diff_canonical_file_metadata(
                            previous.canonical_metadata, candidate.metadata
                        ),
                        observed_at=snapshot.completed_at,
                        created_at=now,
                    )
                )
                changed = replace(
                    existing_asset,
                    display_name=candidate.metadata.display_name,
                    observation_status=ObservationStatus.ACTIVE,
                    current_metadata_version_id=next_version_id,
                    current_version_number=existing_asset.current_version_number + 1,
                    current_fingerprint=candidate.fingerprint,
                    last_observed_at=snapshot.completed_at,
                    last_observed_run_id=run.id,
                    current_validation_status=candidate.metadata.validation_status,
                    observation_status_run_id=(
                        run.id if was_missing else existing_asset.observation_status_run_id
                    ),
                    observation_status_changed_at=(
                        snapshot.completed_at
                        if was_missing
                        else existing_asset.observation_status_changed_at
                    ),
                    row_version=existing_asset.row_version + 1,
                )
                _apply_asset(asset_row, changed)
                if was_missing:
                    reactivated_count += 1
                else:
                    changed_count += 1
                continue

            version_id = uuid4()
            version_ids_by_asset[candidate.asset_id] = version_id
            new_versions.append(
                MetadataVersion(
                    id=version_id,
                    tenant_id=tenant_id,
                    source_id=run.source_id,
                    asset_id=candidate.asset_id,
                    version_number=1,
                    fingerprint=candidate.fingerprint,
                    predecessor_version_id=None,
                    creating_run_id=run.id,
                    canonical_metadata=candidate.metadata,
                    structured_diff=(),
                    observed_at=snapshot.completed_at,
                    created_at=now,
                )
            )
            new_assets.append(
                DataAsset(
                    id=candidate.asset_id,
                    tenant_id=tenant_id,
                    source_id=run.source_id,
                    external_identity=candidate.metadata.identity,
                    external_identity_fingerprint=candidate.external_identity_fingerprint,
                    display_name=candidate.metadata.display_name,
                    asset_type=AssetType.PDF_DOCUMENT,
                    observation_status=ObservationStatus.ACTIVE,
                    current_metadata_version_id=version_id,
                    current_version_number=1,
                    current_fingerprint=candidate.fingerprint,
                    first_seen_at=snapshot.completed_at,
                    last_observed_at=snapshot.completed_at,
                    last_observed_run_id=run.id,
                    row_version=1,
                    current_validation_status=candidate.metadata.validation_status,
                    observation_status_run_id=run.id,
                    observation_status_changed_at=snapshot.completed_at,
                )
            )
            added_count += 1

        missing_count = 0
        potentially_missing = tuple(
            row
            for row in existing
            if row.asset_type == AssetType.PDF_DOCUMENT.value
            and row.observation_status == ObservationStatus.ACTIVE.value
            and row.external_identity_fingerprint
            not in (
                snapshot.present_identity_fingerprints | snapshot.inconclusive_identity_fingerprints
            )
        )
        if potentially_missing:
            scope_row = self.session.scalar(
                select(DiscoveryScopeModel).where(
                    DiscoveryScopeModel.tenant_id == tenant_id,
                    DiscoveryScopeModel.source_id == run.source_id,
                    DiscoveryScopeModel.version_number == run.scope_version,
                )
            )
            if scope_row is None:
                raise ConflictError("Pinned PDF discovery scope is missing")
            scope = _scope_from_model(scope_row)
            if not isinstance(scope, FileDiscoveryScope):
                raise ConflictError("Pinned PDF discovery scope has incompatible shape")
            for asset_row in potentially_missing:
                asset = _asset_from_model(asset_row)
                if not _is_file_missing_eligible(
                    asset,
                    scope,
                    present_identity_fingerprints=snapshot.present_identity_fingerprints,
                    inconclusive_identity_fingerprints=(
                        snapshot.inconclusive_identity_fingerprints
                    ),
                ):
                    continue
                _apply_asset(
                    asset_row,
                    replace(
                        asset,
                        observation_status=ObservationStatus.NOT_OBSERVED,
                        observation_status_run_id=run.id,
                        observation_status_changed_at=snapshot.completed_at,
                        row_version=asset.row_version + 1,
                    ),
                )
                missing_count += 1
        if new_assets:
            self.session.add_all(tuple(_asset_model(asset) for asset in new_assets))
            self.session.flush()
        if new_versions:
            self.session.add_all(tuple(_metadata_model(version) for version in new_versions))
        linked_issues = tuple(
            replace(
                issue,
                asset_id=(
                    issue.asset_id
                    or (
                        _asset_from_model(existing_by_fingerprint[issue.path_fingerprint]).id
                        if issue.path_fingerprint in existing_by_fingerprint
                        else None
                    )
                ),
                metadata_version_id=(
                    version_ids_by_asset.get(issue.asset_id)
                    if issue.asset_id is not None
                    else (
                        _asset_from_model(
                            existing_by_fingerprint[issue.path_fingerprint]
                        ).current_metadata_version_id
                        if issue.path_fingerprint in existing_by_fingerprint
                        else None
                    )
                ),
            )
            for issue in snapshot.issues
        )
        self.add_asset_issues(linked_issues)
        source = _source_from_model(source_row).with_discovery_result(run_id=run.id, now=now)
        counters = replace(
            snapshot.scan_counters,
            candidate_count=(
                added_count
                + unchanged_count
                + changed_count
                + reactivated_count
                + inconclusive_count
            ),
            added_count=added_count,
            unchanged_count=unchanged_count,
            changed_count=changed_count,
            reactivated_count=reactivated_count,
            inconclusive_count=inconclusive_count,
            missing_count=missing_count,
        )
        terminal = run.succeed(
            {
                "result_type": "PDF_DISCOVERY",
                **asdict(counters),
            },
            now=now,
        )
        _apply_source(source_row, source)
        _apply_run(run_row, terminal)
        return terminal

    def publish_complete_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        snapshot: CompleteDiscoverySnapshot,
        now: datetime,
    ) -> OperationRun | None:
        """Publish any complete snapshot onto the shared catalog without a parallel registry."""
        if snapshot.source_type is SourceType.PDF_COLLECTION:
            return self.publish_file_discovery(
                tenant_id,
                run_id,
                execution_token=execution_token,
                expected_row_version=expected_row_version,
                snapshot=snapshot,
                now=now,
            )
        if snapshot.source_type in {SourceType.REST_API, SourceType.MCP}:
            return self._publish_capability_discovery(
                tenant_id,
                run_id,
                execution_token=execution_token,
                expected_row_version=expected_row_version,
                snapshot=snapshot,
                now=now,
            )
        raise ConflictError("Complete snapshot source type is not supported")

    def _publish_capability_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        snapshot: CompleteDiscoverySnapshot,
        now: datetime,
    ) -> OperationRun | None:
        run_row = self._locked_run(tenant_id, run_id)
        if run_row is None:
            return None
        run = _run_from_model(run_row)
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return None
        source_row = self.session.scalar(
            select(RegisteredSourceModel)
            .where(
                RegisteredSourceModel.tenant_id == tenant_id,
                RegisteredSourceModel.id == run.source_id,
            )
            .with_for_update()
        )
        if (
            source_row is None
            or snapshot.source_type.value != source_row.source_type
            or snapshot.configuration_version != run.configuration_version
            or snapshot.scope_version != run.scope_version
        ):
            raise ConflictError("Capability discovery snapshot does not match the operation")
        candidates = tuple(snapshot.candidates)
        if any(
            not isinstance(candidate, CanonicalCapabilityAssetCandidate)
            or candidate.tenant_id != tenant_id
            or candidate.source_id != run.source_id
            for candidate in candidates
        ):
            raise ConflictError("Capability candidates do not belong to the operation")
        existing = tuple(
            self.session.scalars(
                select(DataAssetModel)
                .where(
                    DataAssetModel.tenant_id == tenant_id,
                    DataAssetModel.source_id == run.source_id,
                )
                .with_for_update()
            )
        )
        existing_by_id = {row.id: row for row in existing}
        existing_ids = set(existing_by_id)
        candidate_ids = {candidate.asset_id for candidate in candidates}
        capability_types = {
            AssetType.API_OPERATION.value,
            AssetType.MCP_RESOURCE.value,
            AssetType.MCP_TOOL.value,
        }
        for issue in snapshot.issues:
            subject = issue.subject
            if (
                issue.tenant_id != tenant_id
                or issue.source_id != run.source_id
                or issue.run_id != run.id
                or subject is None
                or issue.path_fingerprint != subject.fingerprint
                or (
                    issue.asset_id is not None
                    and issue.asset_id not in candidate_ids
                    and issue.asset_id not in existing_ids
                )
            ):
                raise ConflictError("Capability issue does not belong to the operation snapshot")
        new_assets: list[DataAsset] = []
        new_versions: list[MetadataVersion] = []
        version_ids_by_asset: dict[UUID, UUID] = {}
        added_count = 0
        unchanged_count = 0
        changed_count = 0
        reactivated_count = 0
        for raw_candidate in candidates:
            candidate = cast(CanonicalCapabilityAssetCandidate, raw_candidate)
            tool_risk, execution_policy = _capability_tool_policy(candidate.metadata)
            asset_row = existing_by_id.get(candidate.asset_id)
            if asset_row is not None:
                existing_asset = _asset_from_model(asset_row)
                if (
                    existing_asset.asset_type is not candidate.metadata.asset_type
                    or existing_asset.external_identity != candidate.metadata.identity
                    or existing_asset.external_identity_fingerprint
                    != candidate.external_identity_fingerprint
                ):
                    raise ConflictError("Capability candidate conflicts with stable asset identity")
                if (
                    candidate.external_identity_fingerprint
                    in snapshot.inconclusive_identity_fingerprints
                ):
                    version_ids_by_asset[candidate.asset_id] = (
                        existing_asset.current_metadata_version_id
                    )
                    continue
                was_absent = existing_asset.observation_status is not ObservationStatus.ACTIVE
                if existing_asset.current_fingerprint == candidate.fingerprint:
                    observed = replace(
                        existing_asset,
                        display_name=candidate.metadata.display_name,
                        observation_status=ObservationStatus.ACTIVE,
                        last_observed_at=snapshot.completed_at,
                        last_observed_run_id=run.id,
                        observation_status_run_id=(
                            run.id if was_absent else existing_asset.observation_status_run_id
                        ),
                        observation_status_changed_at=(
                            snapshot.completed_at
                            if was_absent
                            else existing_asset.observation_status_changed_at
                        ),
                        consecutive_missing_count=0,
                        current_tool_risk=tool_risk,
                        current_execution_policy=execution_policy,
                        row_version=existing_asset.row_version + 1,
                    )
                    _apply_asset(asset_row, observed)
                    version_ids_by_asset[candidate.asset_id] = (
                        existing_asset.current_metadata_version_id
                    )
                    if was_absent:
                        reactivated_count += 1
                    else:
                        unchanged_count += 1
                    continue

                previous_row = self.session.scalar(
                    select(MetadataVersionModel).where(
                        MetadataVersionModel.tenant_id == tenant_id,
                        MetadataVersionModel.source_id == run.source_id,
                        MetadataVersionModel.asset_id == existing_asset.id,
                        MetadataVersionModel.id == existing_asset.current_metadata_version_id,
                    )
                )
                if previous_row is None:
                    raise ConflictError("Current capability metadata version is missing")
                previous = _metadata_from_model(previous_row)
                if not isinstance(previous.canonical_metadata, CanonicalCapabilityMetadata):
                    raise ConflictError("Current capability metadata has incompatible shape")
                next_version_id = uuid4()
                version_ids_by_asset[candidate.asset_id] = next_version_id
                new_versions.append(
                    MetadataVersion(
                        id=next_version_id,
                        tenant_id=tenant_id,
                        source_id=run.source_id,
                        asset_id=candidate.asset_id,
                        version_number=existing_asset.current_version_number + 1,
                        fingerprint=candidate.fingerprint,
                        predecessor_version_id=previous.id,
                        creating_run_id=run.id,
                        canonical_metadata=candidate.metadata,
                        structured_diff=diff_canonical_capability_metadata(
                            previous.canonical_metadata, candidate.metadata
                        ),
                        observed_at=snapshot.completed_at,
                        created_at=now,
                        fingerprint_algorithm=candidate.fingerprint_algorithm,
                    )
                )
                changed = replace(
                    existing_asset,
                    display_name=candidate.metadata.display_name,
                    observation_status=ObservationStatus.ACTIVE,
                    current_metadata_version_id=next_version_id,
                    current_version_number=existing_asset.current_version_number + 1,
                    current_fingerprint=candidate.fingerprint,
                    last_observed_at=snapshot.completed_at,
                    last_observed_run_id=run.id,
                    observation_status_run_id=(
                        run.id if was_absent else existing_asset.observation_status_run_id
                    ),
                    observation_status_changed_at=(
                        snapshot.completed_at
                        if was_absent
                        else existing_asset.observation_status_changed_at
                    ),
                    consecutive_missing_count=0,
                    current_tool_risk=tool_risk,
                    current_execution_policy=execution_policy,
                    row_version=existing_asset.row_version + 1,
                )
                _apply_asset(asset_row, changed)
                if was_absent:
                    reactivated_count += 1
                else:
                    changed_count += 1
                continue

            version_id = uuid4()
            version_ids_by_asset[candidate.asset_id] = version_id
            new_versions.append(
                MetadataVersion(
                    id=version_id,
                    tenant_id=tenant_id,
                    source_id=run.source_id,
                    asset_id=candidate.asset_id,
                    version_number=1,
                    fingerprint=candidate.fingerprint,
                    predecessor_version_id=None,
                    creating_run_id=run.id,
                    canonical_metadata=candidate.metadata,
                    structured_diff=(),
                    observed_at=snapshot.completed_at,
                    created_at=now,
                    fingerprint_algorithm=candidate.fingerprint_algorithm,
                )
            )
            new_assets.append(
                DataAsset(
                    id=candidate.asset_id,
                    tenant_id=tenant_id,
                    source_id=run.source_id,
                    external_identity=candidate.metadata.identity,
                    external_identity_fingerprint=candidate.external_identity_fingerprint,
                    display_name=candidate.metadata.display_name,
                    asset_type=candidate.metadata.asset_type,
                    observation_status=ObservationStatus.ACTIVE,
                    current_metadata_version_id=version_id,
                    current_version_number=1,
                    current_fingerprint=candidate.fingerprint,
                    first_seen_at=snapshot.completed_at,
                    last_observed_at=snapshot.completed_at,
                    last_observed_run_id=run.id,
                    row_version=1,
                    observation_status_run_id=run.id,
                    observation_status_changed_at=snapshot.completed_at,
                    consecutive_missing_count=0,
                    current_tool_risk=tool_risk,
                    current_execution_policy=execution_policy,
                )
            )
            added_count += 1

        missing_count = 0
        deprecated_count = 0
        potentially_missing = tuple(
            row
            for row in existing
            if row.asset_type in capability_types
            and row.external_identity_fingerprint
            not in snapshot.present_identity_fingerprints
            | snapshot.inconclusive_identity_fingerprints
        )
        if potentially_missing:
            scope_row = self.session.scalar(
                select(DiscoveryScopeModel).where(
                    DiscoveryScopeModel.tenant_id == tenant_id,
                    DiscoveryScopeModel.source_id == run.source_id,
                    DiscoveryScopeModel.version_number == run.scope_version,
                )
            )
            if scope_row is None:
                raise ConflictError("Pinned capability discovery scope is missing")
            scope = _scope_from_model(scope_row)
            if not isinstance(scope, CapabilityDiscoveryScope):
                raise ConflictError("Pinned capability discovery scope has incompatible shape")
            for asset_row in potentially_missing:
                asset = _asset_from_model(asset_row)
                if not _is_capability_missing_eligible(
                    asset,
                    scope,
                    present_identity_fingerprints=snapshot.present_identity_fingerprints,
                    inconclusive_identity_fingerprints=(
                        snapshot.inconclusive_identity_fingerprints
                    ),
                ):
                    continue
                next_missing = asset.consecutive_missing_count + 1
                next_status = (
                    ObservationStatus.DEPRECATED
                    if next_missing >= _MISSING_BEFORE_DEPRECATED
                    else ObservationStatus.NOT_OBSERVED
                )
                _apply_asset(
                    asset_row,
                    replace(
                        asset,
                        observation_status=next_status,
                        observation_status_run_id=run.id,
                        observation_status_changed_at=snapshot.completed_at,
                        consecutive_missing_count=next_missing,
                        row_version=asset.row_version + 1,
                    ),
                )
                missing_count += 1
                if next_status is ObservationStatus.DEPRECATED:
                    deprecated_count += 1
        if new_assets:
            self.session.add_all(tuple(_asset_model(asset) for asset in new_assets))
            self.session.flush()
        if new_versions:
            self.session.add_all(tuple(_metadata_model(version) for version in new_versions))
        self.add_asset_issues(snapshot.issues)
        source = _source_from_model(source_row).with_discovery_result(run_id=run.id, now=now)
        result_type = (
            "REST_DISCOVERY" if snapshot.source_type is SourceType.REST_API else "MCP_DISCOVERY"
        )
        excluded_count = max(
            snapshot.scan_counters.examined_count - snapshot.scan_counters.in_scope_count, 0
        )
        counters_payload = {
            "examined_count": snapshot.scan_counters.examined_count,
            "included_count": snapshot.scan_counters.in_scope_count,
            "excluded_count": excluded_count,
            "added_count": added_count,
            "unchanged_count": unchanged_count,
            "changed_count": changed_count,
            "reactivated_count": reactivated_count,
            "missing_count": missing_count,
            "deprecated_count": deprecated_count,
            "warning_count": snapshot.scan_counters.warning_count,
            "invalid_count": snapshot.scan_counters.invalid_count,
        }
        if snapshot.source_type is SourceType.REST_API:
            result_payload: dict[str, object] = {
                "result_type": result_type,
                "complete": True,
                "profile": snapshot.profile or "3.1.1",
                "document_checksum": snapshot.document_checksum or ("0" * 64),
                "raw_snapshot_ref": snapshot.raw_snapshot_ref or "openapi",
                "service": snapshot.service or {},
                "counters": counters_payload,
            }
        else:
            resource_count = 0
            template_count = 0
            tool_count = 0
            risk_counts: dict[str, int] = {}
            policy_counts: dict[str, int] = {}
            for published in snapshot.candidates:
                metadata = getattr(published, "metadata", None)
                identity = getattr(metadata, "identity", None)
                if isinstance(identity, McpResourceIdentity):
                    if identity.resource_kind is McpResourceKind.TEMPLATE:
                        template_count += 1
                    else:
                        resource_count += 1
                elif isinstance(identity, McpToolIdentity):
                    tool_count += 1
                    payload = (
                        metadata.metadata
                        if isinstance(metadata, CanonicalCapabilityMetadata)
                        else {}
                    )
                    risk = str(payload.get("tool_risk") or ToolRiskClassification.UNKNOWN.value)
                    policy = str(
                        payload.get("execution_policy")
                        or ToolExecutionPolicy.DENY_AUTO_INVOKE.value
                    )
                    risk_counts[risk] = risk_counts.get(risk, 0) + 1
                    policy_counts[policy] = policy_counts.get(policy, 0) + 1
            result_payload = {
                "result_type": result_type,
                "complete": True,
                "profile": snapshot.profile or "2025-11-25",
                "raw_snapshot_ref": snapshot.raw_snapshot_ref or "mcp",
                "server": snapshot.service or {},
                "resource_count": resource_count,
                "template_count": template_count,
                "tool_count": tool_count,
                "risk_counts": risk_counts,
                "policy_counts": policy_counts,
                "counters": counters_payload,
            }
        terminal = run.succeed(result_payload, now=now)
        _apply_source(source_row, source)
        _apply_run(run_row, terminal)
        return terminal

    def list_assets(
        self,
        tenant_id: str,
        source_id: UUID | None = None,
        asset_type: AssetType | None = None,
        observation_status: ObservationStatus | None = None,
        validation_status: ValidationStatus | None = None,
        tool_risk: ToolRiskClassification | None = None,
        execution_policy: ToolExecutionPolicy | None = None,
    ) -> Sequence[DataAsset]:
        statement = select(DataAssetModel).where(DataAssetModel.tenant_id == tenant_id)
        if source_id is not None:
            statement = statement.where(DataAssetModel.source_id == source_id)
        if asset_type is not None:
            statement = statement.where(DataAssetModel.asset_type == asset_type.value)
        if observation_status is not None:
            statement = statement.where(
                DataAssetModel.observation_status == observation_status.value
            )
        if validation_status is not None:
            statement = statement.where(
                DataAssetModel.current_validation_status == validation_status.value
            )
        if tool_risk is not None:
            statement = statement.where(DataAssetModel.current_tool_risk == tool_risk.value)
        if execution_policy is not None:
            statement = statement.where(
                DataAssetModel.current_execution_policy == execution_policy.value
            )
        rows = self.session.scalars(
            statement.order_by(DataAssetModel.display_name, DataAssetModel.id)
        )
        return tuple(_asset_from_model(row) for row in rows)

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        row = self.session.scalar(
            select(DataAssetModel).where(
                DataAssetModel.tenant_id == tenant_id,
                DataAssetModel.id == asset_id,
            )
        )
        return _asset_from_model(row) if row is not None else None

    def get_current_version(
        self, tenant_id: str, asset_id: UUID, version_id: UUID
    ) -> MetadataVersion | None:
        row = self.session.scalar(
            select(MetadataVersionModel).where(
                MetadataVersionModel.tenant_id == tenant_id,
                MetadataVersionModel.asset_id == asset_id,
                MetadataVersionModel.id == version_id,
            )
        )
        return _metadata_from_model(row) if row is not None else None

    def list_versions(self, tenant_id: str, asset_id: UUID) -> Sequence[MetadataVersion]:
        rows = self.session.scalars(
            select(MetadataVersionModel)
            .where(
                MetadataVersionModel.tenant_id == tenant_id,
                MetadataVersionModel.asset_id == asset_id,
            )
            .order_by(MetadataVersionModel.version_number.desc())
        )
        return tuple(_metadata_from_model(row) for row in rows)

    def add_asset_version(self, asset: DataAsset, version: MetadataVersion) -> None:
        self.session.add(_asset_model(asset))
        self.session.flush()
        self.session.add(_metadata_model(version))

    def load_document_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        return self.get_asset(tenant_id, asset_id)

    def load_document_index(self, tenant_id: str, asset_id: UUID) -> DocumentIndex | None:
        row = self.session.scalar(
            select(DocumentIndexModel).where(
                DocumentIndexModel.tenant_id == tenant_id,
                DocumentIndexModel.document_asset_id == asset_id,
            )
        )
        return _document_index_from_model(row) if row is not None else None

    def persist_document_index_artifacts(
        self,
        *,
        index: DocumentIndex,
        version: DocumentVersion,
        snapshot: IndexSnapshot,
        chunks: Sequence[DocumentChunk],
        previous_snapshot_id: UUID | None = None,
    ) -> None:
        self.session.merge(_document_version_model(version))
        self.session.merge(_index_snapshot_model(snapshot))
        for chunk in chunks:
            model = _document_chunk_model(chunk)
            merged = self.session.merge(model)
            merged.search_vector = func.to_tsvector("simple", chunk.text)
        if previous_snapshot_id is not None and previous_snapshot_id != snapshot.id:
            self.session.execute(
                update(DocumentChunkModel)
                .where(
                    DocumentChunkModel.tenant_id == index.tenant_id,
                    DocumentChunkModel.snapshot_id == previous_snapshot_id,
                    DocumentChunkModel.state == ChunkLifecycleState.ACTIVE.value,
                )
                .values(state=ChunkLifecycleState.SUPERSEDED.value)
            )
        existing = self.session.scalar(
            select(DocumentIndexModel).where(
                DocumentIndexModel.tenant_id == index.tenant_id,
                DocumentIndexModel.document_asset_id == index.document_asset_id,
            )
        )
        if existing is None:
            self.session.add(_document_index_model(index))
            return
        existing.source_id = index.source_id
        existing.document_role = index.document_role.value
        existing.state = index.state.value
        existing.current_document_version_id = index.current_document_version_id
        existing.current_index_snapshot_id = index.current_index_snapshot_id
        existing.last_index_run_id = index.last_index_run_id
        existing.updated_at = index.updated_at

    def load_document_version_by_identity(
        self,
        tenant_id: str,
        document_asset_id: UUID,
        content_checksum: str,
        indexing_policy_version: str,
    ) -> DocumentVersion | None:
        row = self.session.scalar(
            select(DocumentVersionModel).where(
                DocumentVersionModel.tenant_id == tenant_id,
                DocumentVersionModel.document_asset_id == document_asset_id,
                DocumentVersionModel.content_checksum == content_checksum,
                DocumentVersionModel.indexing_policy_version == indexing_policy_version,
            )
        )
        return _document_version_from_model(row) if row is not None else None

    def load_index_snapshot(self, tenant_id: str, snapshot_id: UUID) -> IndexSnapshot | None:
        row = self.session.scalar(
            select(IndexSnapshotModel).where(
                IndexSnapshotModel.tenant_id == tenant_id,
                IndexSnapshotModel.id == snapshot_id,
            )
        )
        return _index_snapshot_from_model(row) if row is not None else None

    def find_active_index_run(
        self, tenant_id: str, request_fingerprint: str
    ) -> OperationRun | None:
        row = self.session.scalar(
            select(OperationRunModel).where(
                OperationRunModel.tenant_id == tenant_id,
                OperationRunModel.operation_type == OperationType.INDEX_DOCUMENT.value,
                OperationRunModel.request_fingerprint == request_fingerprint,
                OperationRunModel.state.in_(("queued", "starting", "running", "cancel_requested")),
            )
        )
        return _run_from_model(row) if row is not None else None

    def upsert_document_index(self, index: DocumentIndex) -> None:
        existing = self.session.scalar(
            select(DocumentIndexModel).where(
                DocumentIndexModel.tenant_id == index.tenant_id,
                DocumentIndexModel.document_asset_id == index.document_asset_id,
            )
        )
        if existing is None:
            self.session.add(_document_index_model(index))
            return
        existing.source_id = index.source_id
        existing.document_role = index.document_role.value
        existing.state = index.state.value
        existing.current_document_version_id = index.current_document_version_id
        existing.current_index_snapshot_id = index.current_index_snapshot_id
        existing.last_index_run_id = index.last_index_run_id
        existing.updated_at = index.updated_at

    def find_document_index_by_run(self, tenant_id: str, run_id: UUID) -> DocumentIndex | None:
        row = self.session.scalar(
            select(DocumentIndexModel).where(
                DocumentIndexModel.tenant_id == tenant_id,
                DocumentIndexModel.last_index_run_id == run_id,
            )
        )
        return _document_index_from_model(row) if row is not None else None

    def list_current_index_snapshot_ids(self, tenant_id: str) -> tuple[UUID, ...]:
        rows = self.session.scalars(
            select(DocumentIndexModel.current_index_snapshot_id).where(
                DocumentIndexModel.tenant_id == tenant_id,
                DocumentIndexModel.state == DocumentIndexState.INDEXED.value,
                DocumentIndexModel.current_index_snapshot_id.is_not(None),
            )
        )
        return tuple(item for item in rows if item is not None)

    def list_published_index_chunks(
        self,
        tenant_id: str,
        terms: Sequence[str],
    ) -> tuple[tuple[DocumentChunk, DocumentRole, str], ...]:
        statement = (
            select(DocumentChunkModel, DocumentIndexModel, DataAssetModel)
            .join(
                IndexSnapshotModel,
                and_(
                    IndexSnapshotModel.tenant_id == DocumentChunkModel.tenant_id,
                    IndexSnapshotModel.id == DocumentChunkModel.snapshot_id,
                ),
            )
            .join(
                DocumentIndexModel,
                and_(
                    DocumentIndexModel.tenant_id == DocumentChunkModel.tenant_id,
                    DocumentIndexModel.current_index_snapshot_id == DocumentChunkModel.snapshot_id,
                ),
            )
            .join(
                DataAssetModel,
                and_(
                    DataAssetModel.tenant_id == DocumentIndexModel.tenant_id,
                    DataAssetModel.id == DocumentIndexModel.document_asset_id,
                ),
            )
            .where(
                DocumentChunkModel.tenant_id == tenant_id,
                DocumentChunkModel.state == ChunkLifecycleState.ACTIVE.value,
                IndexSnapshotModel.state == "PUBLISHED",
                DocumentIndexModel.state == DocumentIndexState.INDEXED.value,
            )
        )
        cleaned = [term for term in terms if term]
        if cleaned:
            tsquery = func.plainto_tsquery("simple", " ".join(cleaned))
            exact_match = [DocumentChunkModel.exact_terms.contains([term]) for term in cleaned]
            statement = statement.where(
                or_(DocumentChunkModel.search_vector.op("@@")(tsquery), *exact_match)
            )
        rows = self.session.execute(statement).all()
        return tuple(
            (
                _document_chunk_from_model(chunk),
                DocumentRole(index.document_role),
                asset.display_name,
            )
            for chunk, index, asset in rows
        )

    def persist_retrieval_package(
        self,
        *,
        retrieval_id: UUID,
        tenant_id: str,
        principal_id: str,
        target_asset_id: UUID,
        target_asset_version: int,
        retrieval_policy_version: str,
        query_fingerprint: str,
        retrieval_method: str,
        status: str,
        access_filtered_count: int,
        package_id: UUID,
        payload: Mapping[str, object],
        now: datetime,
    ) -> None:
        self.session.add(
            RetrievalRunModel(
                id=retrieval_id,
                tenant_id=tenant_id,
                principal_id=principal_id,
                target_asset_id=target_asset_id,
                target_asset_version=target_asset_version,
                retrieval_policy_version=retrieval_policy_version,
                query_fingerprint=query_fingerprint,
                retrieval_method=retrieval_method,
                status=status,
                access_filtered_count=access_filtered_count,
                context_package_id=package_id,
                created_at=now,
            )
        )
        self.session.add(
            ContextPackageModel(
                id=package_id,
                tenant_id=tenant_id,
                retrieval_id=retrieval_id,
                payload=dict(payload),
                created_at=now,
            )
        )

    def get_context_package_payload(
        self, tenant_id: str, package_id: UUID
    ) -> Mapping[str, object] | None:
        row = self.session.scalar(
            select(ContextPackageModel).where(
                ContextPackageModel.tenant_id == tenant_id,
                ContextPackageModel.id == package_id,
            )
        )
        return dict(row.payload) if row is not None else None

    def load_asset_version_number(
        self, tenant_id: str, asset_id: UUID, version_number: int
    ) -> MetadataVersion | None:
        row = self.session.scalar(
            select(MetadataVersionModel).where(
                MetadataVersionModel.tenant_id == tenant_id,
                MetadataVersionModel.asset_id == asset_id,
                MetadataVersionModel.version_number == version_number,
            )
        )
        return _metadata_from_model(row) if row is not None else None

    def list_asset_field_names(
        self, tenant_id: str, asset_id: UUID, asset_version: int
    ) -> tuple[str, ...]:
        version = self.load_asset_version_number(tenant_id, asset_id, asset_version)
        if version is None:
            return ()
        fields = getattr(version.canonical_metadata, "fields", ())
        return tuple(str(item.name) for item in fields)

    def load_classification_run(self, tenant_id: str, run_id: UUID) -> ClassificationRun | None:
        row = self.session.scalar(
            select(ClassificationRunModel).where(
                ClassificationRunModel.tenant_id == tenant_id,
                ClassificationRunModel.id == run_id,
            )
        )
        return _classification_run_from_model(row) if row is not None else None

    def persist_classification_run(self, run: ClassificationRun) -> None:
        self.session.merge(_classification_run_model(run))

    def complete_classify_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool:
        return self._complete_index_run(
            tenant_id,
            run_id,
            execution_token=execution_token,
            expected_row_version=expected_row_version,
            result=result,
            code=None,
            message=None,
            retryable=None,
            now=now,
        )

    def complete_classify_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        return self._complete_index_run(
            tenant_id,
            run_id,
            execution_token=execution_token,
            expected_row_version=expected_row_version,
            result=None,
            code=code,
            message=message,
            retryable=retryable,
            now=now,
        )

    def insert_review_task(self, task: ReviewTask) -> None:
        self.session.add(_review_task_model(task))
        try:
            self.session.flush()
        except IntegrityError as error:
            raise ConflictError("Catalog state conflicts with existing data") from error

    def load_review_task(self, tenant_id: str, task_id: UUID) -> ReviewTask | None:
        row = self.session.scalar(
            select(ReviewTaskModel).where(
                ReviewTaskModel.tenant_id == tenant_id,
                ReviewTaskModel.id == task_id,
            )
        )
        return _review_task_from_model(row) if row is not None else None

    def bump_review_task_version(
        self, tenant_id: str, task_id: UUID, expected_version: int
    ) -> ReviewTask:
        row = self.session.scalar(
            select(ReviewTaskModel)
            .where(ReviewTaskModel.tenant_id == tenant_id, ReviewTaskModel.id == task_id)
            .with_for_update()
        )
        if row is None:
            raise ReviewContractError(
                Layer1V6ErrorCode.REVIEW_TASK_NOT_FOUND, "Review task was not found"
            )
        if row.version != expected_version:
            raise ReviewContractError(
                Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT,
                "Review task version does not match",
            )
        row.version = expected_version + 1
        self.session.flush()
        return _review_task_from_model(row)

    def list_review_tasks(self, tenant_id: str) -> Sequence[ReviewTask]:
        rows = self.session.scalars(
            select(ReviewTaskModel)
            .where(ReviewTaskModel.tenant_id == tenant_id)
            .order_by(ReviewTaskModel.created_at, ReviewTaskModel.id)
        )
        return tuple(_review_task_from_model(row) for row in rows)

    def persist_review_task(self, task: ReviewTask, *, expected_version: int) -> ReviewTask:
        row = self.session.scalar(
            select(ReviewTaskModel)
            .where(ReviewTaskModel.tenant_id == task.tenant_id, ReviewTaskModel.id == task.id)
            .with_for_update()
        )
        if row is None:
            raise ReviewContractError(
                Layer1V6ErrorCode.REVIEW_TASK_NOT_FOUND, "Review task was not found"
            )
        if row.version != expected_version:
            raise ReviewContractError(
                Layer1V6ErrorCode.REVIEW_VERSION_CONFLICT,
                "Review task version does not match",
            )
        mapped = _review_task_model(task)
        row.version = mapped.version
        row.status = mapped.status
        row.assignment_status = mapped.assignment_status
        row.claimed_by = mapped.claimed_by
        row.claimed_at = mapped.claimed_at
        row.sla_status = mapped.sla_status
        row.quorum_status = mapped.quorum_status
        self.session.flush()
        return _review_task_from_model(row)

    def insert_review_assignment(
        self,
        *,
        tenant_id: str,
        task_id: UUID,
        actor_id: str,
        from_actor_id: str | None,
        to_actor_id: str | None,
        action: str,
        reason: str | None,
        task_version_after: int,
        occurred_at: datetime,
    ) -> None:
        self.session.add(
            ReviewAssignmentModel(
                id=uuid4(),
                tenant_id=tenant_id,
                task_id=task_id,
                actor_id=actor_id,
                from_actor_id=from_actor_id,
                to_actor_id=to_actor_id,
                action=action,
                reason=reason,
                task_version_after=task_version_after,
                occurred_at=occurred_at,
            )
        )

    def list_review_assignments(
        self, tenant_id: str, task_id: UUID
    ) -> Sequence[Mapping[str, object]]:
        rows = self.session.scalars(
            select(ReviewAssignmentModel)
            .where(
                ReviewAssignmentModel.tenant_id == tenant_id,
                ReviewAssignmentModel.task_id == task_id,
            )
            .order_by(ReviewAssignmentModel.occurred_at, ReviewAssignmentModel.id)
        )
        return tuple(
            {
                "actor_id": row.actor_id,
                "from_actor_id": row.from_actor_id,
                "to_actor_id": row.to_actor_id,
                "action": row.action,
                "reason": row.reason,
                "task_version_after": row.task_version_after,
            }
            for row in rows
        )

    def find_review_decision_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> Mapping[str, object] | None:
        row = self.session.scalar(
            select(ReviewDecisionModel).where(
                ReviewDecisionModel.tenant_id == tenant_id,
                ReviewDecisionModel.idempotency_key == idempotency_key,
            )
        )
        if row is None:
            return None
        annotations = self.session.scalars(
            select(VerifiedAnnotationModel).where(VerifiedAnnotationModel.decision_id == row.id)
        )
        vote = self.session.scalar(
            select(ReviewVoteModel).where(ReviewVoteModel.decision_id == row.id)
        )
        return {
            "id": row.id,
            "tenant_id": row.tenant_id,
            "task_id": row.task_id,
            "task_version_seen": row.task_version_seen,
            "action": row.action,
            "reviewer_id": row.reviewer_id,
            "reason": row.reason,
            "idempotency_key": row.idempotency_key,
            "quorum_status_after": row.quorum_status_after,
            "publish_eligible": row.publish_eligible,
            "occurred_at": row.occurred_at,
            "vote": None
            if vote is None
            else {
                "id": vote.id,
                "tenant_id": vote.tenant_id,
                "task_id": vote.task_id,
                "decision_id": vote.decision_id,
                "reviewer_id": vote.reviewer_id,
                "action": vote.action,
                "occurred_at": vote.occurred_at,
            },
            "annotations": tuple(_verified_record(item) for item in annotations),
        }

    def insert_review_decision(self, payload: Mapping[str, object]) -> None:
        self.session.add(
            ReviewDecisionModel(
                id=UUID(str(payload["id"])),
                tenant_id=str(payload["tenant_id"]),
                task_id=UUID(str(payload["task_id"])),
                task_version_seen=int(payload["task_version_seen"]),
                action=str(payload["action"]),
                reviewer_id=str(payload["reviewer_id"]),
                reason=payload.get("reason"),  # type: ignore[arg-type]
                idempotency_key=str(payload["idempotency_key"]),
                quorum_status_after=str(payload["quorum_status_after"]),
                publish_eligible=bool(payload["publish_eligible"]),
                occurred_at=cast(datetime, payload["occurred_at"]),
            )
        )

    def insert_review_vote(self, payload: Mapping[str, object]) -> None:
        self.session.add(
            ReviewVoteModel(
                id=UUID(str(payload["id"])),
                tenant_id=str(payload["tenant_id"]),
                task_id=UUID(str(payload["task_id"])),
                decision_id=UUID(str(payload["decision_id"])),
                reviewer_id=str(payload["reviewer_id"]),
                action=str(payload["action"]),
                occurred_at=cast(datetime, payload["occurred_at"]),
            )
        )

    def insert_field_correction(self, payload: Mapping[str, object]) -> None:
        self.session.add(
            FieldCorrectionModel(
                id=UUID(str(payload.get("id") or uuid4())),
                tenant_id=str(payload["tenant_id"]),
                decision_id=UUID(str(payload["decision_id"])),
                claim_id=UUID(str(payload["claim_id"])),
                field_path=str(payload["field_path"]),
                old_value=str(payload["old_value"]),
                new_value=str(payload["new_value"]),
                reason=str(payload["reason"]),
                controlled_ref=payload.get("controlled_ref"),  # type: ignore[arg-type]
            )
        )

    def insert_feedback_record(self, payload: Mapping[str, object]) -> None:
        body = payload.get("payload")
        self.session.add(
            FeedbackRecordModel(
                id=UUID(str(payload["id"])),
                tenant_id=str(payload["tenant_id"]),
                decision_id=UUID(str(payload["decision_id"])),
                task_id=UUID(str(payload["task_id"])),
                payload=dict(body) if isinstance(body, Mapping) else dict(payload),
                created_at=cast(datetime, payload["created_at"]),
            )
        )

    def insert_reverification_link(self, payload: Mapping[str, object]) -> None:
        previous = payload.get("previous_decision_id")
        self.session.add(
            ReverificationLinkModel(
                id=UUID(str(payload.get("id") or uuid4())),
                tenant_id=str(payload["tenant_id"]),
                previous_task_id=UUID(str(payload["previous_task_id"])),
                previous_decision_id=None if previous is None else UUID(str(previous)),
                new_task_id=UUID(str(payload["new_task_id"])),
                created_at=cast(datetime, payload["created_at"]),
            )
        )

    def find_latest_review_decision_for_task(
        self, tenant_id: str, task_id: UUID
    ) -> Mapping[str, object] | None:
        row = self.session.scalar(
            select(ReviewDecisionModel)
            .where(
                ReviewDecisionModel.tenant_id == tenant_id,
                ReviewDecisionModel.task_id == task_id,
            )
            .order_by(ReviewDecisionModel.occurred_at.desc())
        )
        if row is None:
            return None
        return {
            "id": row.id,
            "tenant_id": row.tenant_id,
            "task_id": row.task_id,
            "action": row.action,
            "reason": row.reason,
            "idempotency_key": row.idempotency_key,
            "occurred_at": row.occurred_at,
        }

    def persist_verified_annotations(self, annotations: Sequence[Mapping[str, object]]) -> None:
        for raw in annotations:
            self.session.add(
                VerifiedAnnotationModel(
                    id=UUID(str(raw.get("annotation_id") or raw.get("id"))),
                    annotation_version=int(raw.get("annotation_version") or 1),
                    tenant_id=str(raw["tenant_id"]),
                    asset_id=UUID(str(raw["asset_id"])),
                    asset_version=int(raw["asset_version"]),
                    target_level=str(raw["target_level"]),
                    field_name=raw.get("field_name"),  # type: ignore[arg-type]
                    annotation_type=str(raw.get("annotation_type") or raw.get("claim_type")),
                    verified_value=str(raw["verified_value"]),
                    controlled_ref=raw.get("controlled_ref"),  # type: ignore[arg-type]
                    status=str(raw.get("status") or "VERIFIED"),
                    proposal_id=UUID(str(raw["proposal_id"])),
                    claim_id=(
                        None if raw.get("claim_id") is None else UUID(str(raw.get("claim_id")))
                    ),
                    decision_id=UUID(str(raw["decision_id"])),
                    evidence_ids=list(raw.get("evidence_ids") or ()),
                    verified_at=cast(datetime, raw["verified_at"]),
                    policy_version=str(raw["policy_version"]),
                    effective=bool(raw.get("effective", True)),
                )
            )

    def mark_verified_annotations_stale(
        self,
        tenant_id: str,
        asset_id: UUID,
        asset_version: int,
        field_paths: Sequence[str],
    ) -> None:
        if not field_paths:
            return
        rows = self.session.scalars(
            select(VerifiedAnnotationModel).where(
                VerifiedAnnotationModel.tenant_id == tenant_id,
                VerifiedAnnotationModel.asset_id == asset_id,
                VerifiedAnnotationModel.asset_version == asset_version,
                VerifiedAnnotationModel.status == "VERIFIED",
            )
        )
        wanted = set(field_paths)
        for row in rows:
            path = row.field_name or ""
            if path in wanted:
                row.status = "STALE"
        self.session.flush()

    def insert_publish_eligibility(self, payload: Mapping[str, object]) -> None:
        created = payload.get("occurred_at")
        if created is None:
            created = payload["created_at"]
        self.session.add(
            PublishEligibilityModel(
                command_id=UUID(str(payload["command_id"])),
                tenant_id=str(payload["tenant_id"]),
                asset_id=UUID(str(payload["asset_id"])),
                asset_version=int(payload["asset_version"]),
                review_task_id=UUID(str(payload["review_task_id"])),
                decision_id=UUID(str(payload["decision_id"])),
                verified_annotation_ids=list(payload.get("verified_annotation_ids") or ()),
                eligible=True,
                created_at=cast(datetime, created),
                correlation_id=UUID(str(payload["correlation_id"])),
            )
        )

    def record_review_audit(self, payload: Mapping[str, object]) -> None:
        del payload

    def find_review_task_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> ReviewTask | None:
        row = self.session.scalar(
            select(ReviewTaskModel).where(
                ReviewTaskModel.tenant_id == tenant_id,
                ReviewTaskModel.idempotency_key == idempotency_key,
            )
        )
        return _review_task_from_model(row) if row is not None else None

    def find_active_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None:
        row = self.session.scalar(
            select(ReviewTaskModel).where(
                ReviewTaskModel.tenant_id == tenant_id,
                ReviewTaskModel.asset_id == asset_id,
                ReviewTaskModel.asset_version == asset_version,
                ReviewTaskModel.input_fingerprint == input_fingerprint,
                ReviewTaskModel.policy_version == policy_version,
                ReviewTaskModel.primary_reason_code == primary_reason_code,
                ReviewTaskModel.status.in_(
                    (
                        ReviewTaskStatus.PENDING.value,
                        ReviewTaskStatus.CLAIMED.value,
                        ReviewTaskStatus.MORE_CONTEXT.value,
                    )
                ),
            )
        )
        return _review_task_from_model(row) if row is not None else None

    def find_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None:
        row = self.session.scalar(
            select(ReviewTaskModel)
            .where(
                ReviewTaskModel.tenant_id == tenant_id,
                ReviewTaskModel.asset_id == asset_id,
                ReviewTaskModel.asset_version == asset_version,
                ReviewTaskModel.input_fingerprint == input_fingerprint,
                ReviewTaskModel.policy_version == policy_version,
                ReviewTaskModel.primary_reason_code == primary_reason_code,
            )
            .order_by(ReviewTaskModel.created_at.desc())
        )
        return _review_task_from_model(row) if row is not None else None

    def append_review_outbox(
        self,
        *,
        event_type: str,
        tenant_id: str,
        review_task_id: UUID,
        task_version: int,
        payload: Mapping[str, object],
        correlation_id: UUID,
        causation_id: UUID | None,
        occurred_at: datetime,
    ) -> None:
        self.session.add(
            ReviewOutboxEventModel(
                event_id=uuid4(),
                schema_version="6.0",
                event_type=event_type,
                tenant_id=tenant_id,
                review_task_id=review_task_id,
                task_version=task_version,
                payload=dict(payload),
                correlation_id=correlation_id,
                causation_id=causation_id,
                occurred_at=occurred_at,
                state="pending",
            )
        )

    def insert_pending_publication(self, publication: Publication) -> None:
        duplicate = self.find_publication_by_idempotency(
            publication.tenant_id, publication.idempotency_key
        )
        if duplicate is not None:
            raise ConflictError("Publication already exists")
        self.session.add(_publication_model(publication))

    def get_publication(self, tenant_id: str, publication_id: UUID) -> Publication | None:
        row = self.session.scalar(
            select(PublicationModel).where(
                PublicationModel.tenant_id == tenant_id,
                PublicationModel.id == publication_id,
            )
        )
        return _publication_from_model(row) if row is not None else None

    def find_publication_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> Publication | None:
        row = self.session.scalar(
            select(PublicationModel).where(
                PublicationModel.tenant_id == tenant_id,
                PublicationModel.idempotency_key == idempotency_key,
            )
        )
        return _publication_from_model(row) if row is not None else None

    def append_publication_attempt(
        self, tenant_id: str, publication_id: UUID, attempt: PublicationAttempt
    ) -> None:
        self.session.add(
            PublicationAttemptModel(
                id=uuid4(),
                tenant_id=tenant_id,
                publication_id=publication_id,
                attempt_number=attempt.attempt_number,
                started_at=attempt.started_at,
                finished_at=attempt.finished_at,
                result=attempt.result,
                error_code=attempt.error_code,
                retryable=attempt.retryable,
            )
        )

    def persist_publication(self, publication: Publication) -> None:
        self.session.merge(_publication_model(publication))

    def list_publications_for_asset(
        self,
        tenant_id: str,
        asset_id: UUID,
        asset_version: int | None = None,
    ) -> Sequence[Publication]:
        statement = select(PublicationModel).where(
            PublicationModel.tenant_id == tenant_id,
            PublicationModel.asset_id == asset_id,
        )
        if asset_version is not None:
            statement = statement.where(PublicationModel.asset_version == asset_version)
        rows = self.session.scalars(statement.order_by(PublicationModel.updated_at.desc())).all()
        return tuple(_publication_from_model(row) for row in rows)

    def persist_catalog_projection(
        self,
        *,
        publication_id: UUID,
        projection: object,
    ) -> None:
        payload = cast(DesiredCatalogProjection, projection)
        self.session.add(
            CatalogProjectionModel(
                id=uuid4(),
                tenant_id=payload.tenant_id,
                publication_id=publication_id,
                desired_catalog_version=payload.desired_catalog_version,
                catalog_fqn=payload.catalog_fqn,
                mapping_version=payload.mapping_version,
                fingerprint=payload.fingerprint.value,
                body=dict(payload.body),
            )
        )

    def persist_catalog_reference(
        self,
        *,
        tenant_id: str,
        publication_id: UUID,
        external_id: str,
        catalog_kind: str,
        catalog_fqn: str,
        external_version: str,
        etag: str,
        published_at: datetime,
    ) -> None:
        self.session.add(
            CatalogReferenceModel(
                id=uuid4(),
                tenant_id=tenant_id,
                publication_id=publication_id,
                external_id=external_id,
                catalog_kind=catalog_kind,
                catalog_fqn=catalog_fqn,
                external_version=external_version,
                etag=etag,
                published_at=published_at,
            )
        )

    def get_catalog_reference_by_fqn(
        self, tenant_id: str, catalog_fqn: str
    ) -> Mapping[str, object] | None:
        row = self.session.scalar(
            select(CatalogReferenceModel).where(
                CatalogReferenceModel.tenant_id == tenant_id,
                CatalogReferenceModel.catalog_fqn == catalog_fqn,
            )
        )
        if row is None:
            return None
        return {
            "tenant_id": row.tenant_id,
            "publication_id": row.publication_id,
            "external_id": row.external_id,
            "catalog_kind": row.catalog_kind,
            "catalog_fqn": row.catalog_fqn,
            "external_version": row.external_version,
            "etag": row.etag,
            "published_at": row.published_at,
        }

    def persist_processing_plan(self, plan: ProcessingPlan, *, publication_id: UUID) -> None:
        stored_ref = dict(plan.catalog_ref or {})
        stored_ref["pii_summary"] = list(plan.pii_summary)
        stored_ref["quality_gates"] = [dict(item) for item in plan.quality_gates]
        self.session.merge(
            ProcessingPlanModel(
                processing_plan_id=plan.processing_plan_id,
                processing_plan_version=plan.processing_plan_version,
                schema_version=plan.schema_version,
                tenant_id=plan.tenant_id,
                publication_id=publication_id,
                asset_id=plan.asset_id,
                asset_version=plan.asset_version,
                asset_type=plan.asset_type,
                trust_state=plan.trust_state.value,
                catalog_ref=stored_ref,
                created_at=plan.created_at,
                correlation_id=plan.correlation_id,
                plan_fingerprint=plan.plan_fingerprint,
                status=plan.status.value,
                source_id=plan.source_id,
                source_type=plan.source_type,
                raw_reference=plan.raw_reference,
                recommended_processors=list(plan.recommended_processors),
            )
        )

    def get_processing_plan(
        self, tenant_id: str, plan_id: UUID, version: int | None = None
    ) -> ProcessingPlan | None:
        statement = select(ProcessingPlanModel).where(
            ProcessingPlanModel.tenant_id == tenant_id,
            ProcessingPlanModel.processing_plan_id == plan_id,
        )
        if version is None:
            statement = statement.order_by(ProcessingPlanModel.processing_plan_version.desc())
        else:
            statement = statement.where(ProcessingPlanModel.processing_plan_version == version)
        row = self.session.scalar(statement)
        return _processing_plan_from_model(row) if row is not None else None

    def list_processing_plans_for_asset(
        self, tenant_id: str, asset_id: UUID
    ) -> Sequence[ProcessingPlan]:
        rows = self.session.scalars(
            select(ProcessingPlanModel).where(
                ProcessingPlanModel.tenant_id == tenant_id,
                ProcessingPlanModel.asset_id == asset_id,
            )
        ).all()
        return tuple(_processing_plan_from_model(row) for row in rows)

    def append_publication_outbox(
        self,
        *,
        event_type: str,
        tenant_id: str,
        publication_id: UUID,
        payload: Mapping[str, object],
        correlation_id: UUID,
        occurred_at: datetime,
    ) -> None:
        raw_event_id = payload.get("event_id")
        try:
            event_id = UUID(str(raw_event_id)) if raw_event_id is not None else uuid4()
        except ValueError:
            event_id = uuid4()
        schema_version = str(payload.get("schema_version") or "1.0")
        self.session.add(
            PublicationOutboxEventModel(
                event_id=event_id,
                schema_version=schema_version,
                event_type=event_type,
                tenant_id=tenant_id,
                publication_id=publication_id,
                payload=dict(payload),
                correlation_id=correlation_id,
                occurred_at=occurred_at,
                state="PENDING",
            )
        )

    def list_publication_outbox(
        self,
        tenant_id: str,
        publication_id: UUID,
        *,
        states: Sequence[OutboxState] | None = None,
    ) -> Sequence[PublicationOutboxEvent]:
        statement = select(PublicationOutboxEventModel).where(
            PublicationOutboxEventModel.tenant_id == tenant_id,
            PublicationOutboxEventModel.publication_id == publication_id,
        )
        if states is not None:
            statement = statement.where(
                PublicationOutboxEventModel.state.in_([item.value for item in states])
            )
        rows = self.session.scalars(
            statement.order_by(
                PublicationOutboxEventModel.occurred_at,
                PublicationOutboxEventModel.event_type,
            )
        ).all()
        return tuple(_publication_outbox_from_model(row) for row in rows)

    def claim_publication_outbox(self, event_id: UUID) -> PublicationOutboxEvent:
        return self._transition_publication_outbox(event_id, OutboxState.CLAIMED)

    def mark_publication_outbox_sent(self, event_id: UUID) -> PublicationOutboxEvent:
        return self._transition_publication_outbox(event_id, OutboxState.SENT)

    def mark_publication_outbox_failed(self, event_id: UUID) -> PublicationOutboxEvent:
        return self._transition_publication_outbox(event_id, OutboxState.FAILED)

    def _transition_publication_outbox(
        self, event_id: UUID, target: OutboxState
    ) -> PublicationOutboxEvent:
        row = self.session.get(PublicationOutboxEventModel, event_id)
        if row is None:
            raise ConflictError("Publication outbox event was not found")
        current = _publication_outbox_from_model(row)
        if target is OutboxState.CLAIMED:
            updated = current.claim()
        elif target is OutboxState.SENT:
            updated = current.mark_sent()
        else:
            updated = current.mark_failed()
        row.state = updated.state.value
        return updated

    def persist_reconciliation_report(
        self,
        *,
        tenant_id: str,
        publication_id: UUID,
        result: str,
        internal_version: int,
        external_version: str | None,
        etag_stored: str | None,
        etag_seen: str | None,
        field_diff: Mapping[str, object],
        created_at: datetime,
    ) -> None:
        self.session.add(
            ReconciliationReportModel(
                id=uuid4(),
                tenant_id=tenant_id,
                publication_id=publication_id,
                result=result,
                internal_version=internal_version,
                external_version=external_version,
                etag_stored=etag_stored,
                etag_seen=etag_seen,
                field_diff=dict(field_diff),
                created_at=created_at,
            )
        )

    def persist_evidence_links(
        self,
        tenant_id: str,
        links: Sequence[Mapping[str, object]],
    ) -> None:
        for raw in links:
            self.session.add(
                EvidenceLinkModel(
                    claim_id=UUID(str(raw["claim_id"])),
                    evidence_id=str(raw["evidence_id"]),
                    tenant_id=tenant_id,
                    evidence_kind=str(raw["evidence_kind"]),
                    support_note=raw.get("support_note"),  # type: ignore[arg-type]
                )
            )

    def persist_glossary_candidates(
        self,
        tenant_id: str,
        run_id: UUID,
        candidates: Sequence[Mapping[str, object]],
    ) -> None:
        for raw in candidates:
            self.session.add(
                GlossaryCandidateModel(
                    id=UUID(str(raw["id"])),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    term_id=raw.get("term_id"),  # type: ignore[arg-type]
                    term_name=raw.get("term_name"),  # type: ignore[arg-type]
                    term_version=raw.get("term_version"),  # type: ignore[arg-type]
                    match_method=str(raw["match_method"]),
                    match_score=float(raw["match_score"]),
                    constraint_status=str(raw["constraint_status"]),
                    snapshot_version=str(raw["snapshot_version"]),
                    unmapped_text=raw.get("unmapped_text"),  # type: ignore[arg-type]
                )
            )

    def persist_annotation_proposal(self, proposal: Mapping[str, object]) -> None:
        self.session.merge(
            AnnotationProposalModel(
                proposal_id=UUID(str(proposal["proposal_id"])),
                tenant_id=str(proposal["tenant_id"]),
                run_id=UUID(str(proposal["run_id"])),
                asset_id=UUID(str(proposal["asset_id"])),
                asset_version=int(proposal["asset_version"]),
                state=str(proposal["state"]),
                summary_confidence=proposal.get("summary_confidence"),  # type: ignore[arg-type]
                llm_stage_status=str(proposal["llm_stage_status"]),
                route_recommendation=str(proposal["route_recommendation"]),
                route_reason_code=str(proposal["route_reason_code"]),
                created_at=cast(datetime, proposal["created_at"]),
            )
        )

    def persist_safety_decision(self, decision: Mapping[str, object]) -> None:
        self.session.merge(
            SafetyDecisionModel(
                run_id=UUID(str(decision["run_id"])),
                tenant_id=str(decision["tenant_id"]),
                decision=str(decision["decision"]),
                detector=str(decision["detector"]),
                reason_code=str(decision["reason_code"]),
                cloud_llm_called=bool(decision["cloud_llm_called"]),
            )
        )

    def persist_conflict_reports(
        self,
        tenant_id: str,
        run_id: UUID,
        reports: Sequence[Mapping[str, object]],
    ) -> None:
        for raw in reports:
            self.session.add(
                ConflictReportModel(
                    conflict_id=UUID(str(raw["conflict_id"])),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    left_ref=str(raw["left_ref"]),
                    right_ref=str(raw["right_ref"]),
                    left_value=str(raw["left_value"]),
                    right_value=str(raw["right_value"]),
                    severity=str(raw["severity"]),
                    reason=str(raw["reason"]),
                    suggested_route=str(raw["suggested_route"]),
                )
            )

    def list_verified_annotations(
        self, tenant_id: str, asset_id: UUID, asset_version: int
    ) -> Sequence[Mapping[str, object]]:
        rows = self.session.scalars(
            select(VerifiedAnnotationModel).where(
                VerifiedAnnotationModel.tenant_id == tenant_id,
                VerifiedAnnotationModel.asset_id == asset_id,
                VerifiedAnnotationModel.asset_version == asset_version,
                VerifiedAnnotationModel.effective.is_(True),
                VerifiedAnnotationModel.status == "VERIFIED",
            )
        )
        return tuple(_verified_record(row) for row in rows)

    def list_conflict_reports(self, tenant_id: str, run_id: UUID) -> Sequence[Mapping[str, object]]:
        rows = self.session.scalars(
            select(ConflictReportModel).where(
                ConflictReportModel.tenant_id == tenant_id,
                ConflictReportModel.run_id == run_id,
            )
        )
        return tuple(
            {
                "conflict_id": row.conflict_id,
                "left_ref": row.left_ref,
                "right_ref": row.right_ref,
                "left_value": row.left_value,
                "right_value": row.right_value,
                "severity": row.severity,
                "reason": row.reason,
                "suggested_route": row.suggested_route,
            }
            for row in rows
        )

    def load_annotation_proposal(self, tenant_id: str, run_id: UUID) -> Mapping[str, object] | None:
        row = self.session.scalar(
            select(AnnotationProposalModel).where(
                AnnotationProposalModel.tenant_id == tenant_id,
                AnnotationProposalModel.run_id == run_id,
            )
        )
        if row is None:
            return None
        return {
            "proposal_id": row.proposal_id,
            "tenant_id": row.tenant_id,
            "run_id": row.run_id,
            "asset_id": row.asset_id,
            "asset_version": row.asset_version,
            "state": row.state,
            "summary_confidence": row.summary_confidence,
            "llm_stage_status": row.llm_stage_status,
            "route_recommendation": row.route_recommendation,
            "route_reason_code": row.route_reason_code,
            "created_at": row.created_at,
        }

    def load_safety_decision(self, tenant_id: str, run_id: UUID) -> Mapping[str, object] | None:
        row = self.session.scalar(
            select(SafetyDecisionModel).where(
                SafetyDecisionModel.tenant_id == tenant_id,
                SafetyDecisionModel.run_id == run_id,
            )
        )
        if row is None:
            return None
        return {
            "decision": row.decision,
            "reason_code": row.reason_code,
            "detector": row.detector,
            "cloud_llm_called": row.cloud_llm_called,
        }

    def list_semantic_claims(self, tenant_id: str, run_id: UUID) -> Sequence[Mapping[str, object]]:
        rows = self.session.scalars(
            select(SemanticClaimModel).where(
                SemanticClaimModel.tenant_id == tenant_id,
                SemanticClaimModel.run_id == run_id,
            )
        )
        return tuple(
            {
                "claim_id": row.claim_id,
                "target_level": row.target_level,
                "target_field_path": row.target_field_path,
                "claim_type": row.claim_type,
                "proposed_value": row.proposed_value,
                "term_id": row.term_id,
                "term_version": row.term_version,
                "method": row.method,
                "confidence": row.confidence,
                "confidence_breakdown": dict(row.confidence_breakdown),
                "conflict_severity": row.conflict_severity,
                "verification_status": row.verification_status,
                "explanation": row.explanation,
            }
            for row in rows
        )

    def list_evidence_links(self, tenant_id: str, run_id: UUID) -> Sequence[Mapping[str, object]]:
        claims = {
            row.claim_id
            for row in self.session.scalars(
                select(SemanticClaimModel).where(
                    SemanticClaimModel.tenant_id == tenant_id,
                    SemanticClaimModel.run_id == run_id,
                )
            )
        }
        if not claims:
            return ()
        rows = self.session.scalars(
            select(EvidenceLinkModel).where(
                EvidenceLinkModel.tenant_id == tenant_id,
                EvidenceLinkModel.claim_id.in_(claims),
            )
        )
        return tuple(
            {
                "claim_id": row.claim_id,
                "evidence_id": row.evidence_id,
                "evidence_kind": row.evidence_kind,
                "support_note": row.support_note,
            }
            for row in rows
        )

    def persist_rule_signals(
        self,
        tenant_id: str,
        run_id: UUID,
        signals: Sequence[Mapping[str, object]],
    ) -> None:
        for raw in signals:
            self.session.add(
                RuleSignalModel(
                    signal_id=UUID(str(raw["signal_id"])),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    rule_id=str(raw["rule_id"]),
                    rule_version=str(raw["rule_version"]),
                    claim_type=str(raw["claim_type"]),
                    target_level=str(raw["target_level"]),
                    target_field_path=raw.get("target_field_path"),  # type: ignore[arg-type]
                    proposed_value=str(raw["proposed_value"]),
                    score=float(raw["score"]),
                    evidence_ref=str(raw["evidence_ref"]),
                    explanation=str(raw["explanation"]),
                    created_at=cast(datetime, raw["created_at"]),
                )
            )

    def persist_semantic_claims(
        self,
        tenant_id: str,
        run_id: UUID,
        claims: Sequence[Mapping[str, object]],
    ) -> None:
        for raw in claims:
            self.session.add(
                SemanticClaimModel(
                    claim_id=UUID(str(raw["claim_id"])),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    asset_id=UUID(str(raw["asset_id"])),
                    asset_version=int(raw["asset_version"]),
                    target_level=str(raw["target_level"]),
                    target_field_path=raw.get("target_field_path"),  # type: ignore[arg-type]
                    claim_type=str(raw["claim_type"]),
                    proposed_value=str(raw["proposed_value"]),
                    term_id=raw.get("term_id"),  # type: ignore[arg-type]
                    term_version=raw.get("term_version"),  # type: ignore[arg-type]
                    method=str(raw["method"]),
                    confidence=float(raw["confidence"]),
                    confidence_breakdown=dict(
                        cast(Mapping[str, object], raw["confidence_breakdown"])
                    ),
                    conflict_severity=str(raw["conflict_severity"]),
                    verification_status=str(raw["verification_status"]),
                    explanation=str(raw["explanation"]),
                    input_fingerprint=str(raw["input_fingerprint"]),
                    created_at=cast(datetime, raw["created_at"]),
                )
            )


def _classification_run_from_model(row: ClassificationRunModel) -> ClassificationRun:
    return ClassificationRun(
        id=row.id,
        tenant_id=row.tenant_id,
        source_id=row.source_id,
        asset_id=row.asset_id,
        asset_version=row.asset_version,
        mode=ClassificationMode(row.mode),
        effective_mode=ClassificationMode(row.effective_mode),
        degraded_execution=row.degraded_execution,
        stage=ClassificationStage(row.stage),
        input_fingerprint=row.input_fingerprint,
        policy_version=row.policy_version,
        versions=ComponentVersionSet(
            rule_version=row.rule_version,
            glossary_version=row.glossary_version,
            context_package_id=row.context_package_id,
            context_fingerprint=row.context_fingerprint,
            prompt_template_version=row.prompt_template_version,
            output_schema_version=row.output_schema_version,
            llm_provider_profile=row.llm_provider_profile,
            llm_model_version=row.llm_model_version,
        ),
        idempotency_key=row.idempotency_key,
        initiated_by=row.initiated_by,
        error_code=row.error_code,
        created_at=row.created_at,
        updated_at=row.updated_at,
        expanded_retrieval_id=row.expanded_retrieval_id,
    )


def _classification_run_model(run: ClassificationRun) -> ClassificationRunModel:
    return ClassificationRunModel(
        id=run.id,
        tenant_id=run.tenant_id,
        source_id=run.source_id,
        asset_id=run.asset_id,
        asset_version=run.asset_version,
        mode=run.mode.value,
        effective_mode=run.effective_mode.value,
        degraded_execution=run.degraded_execution,
        stage=run.stage.value,
        input_fingerprint=run.input_fingerprint,
        policy_version=run.policy_version,
        rule_version=run.versions.rule_version,
        glossary_version=run.versions.glossary_version,
        context_package_id=run.versions.context_package_id,
        context_fingerprint=run.versions.context_fingerprint,
        prompt_template_version=run.versions.prompt_template_version,
        output_schema_version=run.versions.output_schema_version,
        llm_provider_profile=run.versions.llm_provider_profile,
        llm_model_version=run.versions.llm_model_version,
        expanded_retrieval_id=run.expanded_retrieval_id,
        idempotency_key=run.idempotency_key,
        initiated_by=run.initiated_by,
        error_code=run.error_code,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def _review_task_from_model(row: ReviewTaskModel) -> ReviewTask:
    reasons = row.reason_codes
    if not isinstance(reasons, list):
        reasons = []
    return ReviewTask(
        id=row.id,
        version=row.version,
        tenant_id=row.tenant_id,
        asset_id=row.asset_id,
        asset_version=row.asset_version,
        proposal_id=row.proposal_id,
        classification_run_id=row.classification_run_id,
        input_fingerprint=row.input_fingerprint,
        evidence_fingerprint=row.evidence_fingerprint,
        review_type=ReviewType(row.review_type),
        reason_codes=tuple(str(item) for item in reasons),
        primary_reason_code=row.primary_reason_code,
        required_domain=row.required_domain,
        required_role=ReviewerRole(row.required_role),
        required_approval_count=row.required_approval_count,
        priority=ReviewPriority(row.priority),
        status=ReviewTaskStatus(row.status),
        assignment_status=AssignmentStatus(row.assignment_status),
        claimed_by=row.claimed_by,
        claimed_at=row.claimed_at,
        sla_due_at=row.sla_due_at,
        sla_status=SlaStatus(row.sla_status),
        quorum_status=QuorumStatus(row.quorum_status),
        policy_version=row.policy_version,
        correlation_id=row.correlation_id,
        causation_id=row.causation_id,
        idempotency_key=row.idempotency_key,
        created_at=row.created_at,
    )


def _review_task_model(task: ReviewTask) -> ReviewTaskModel:
    return ReviewTaskModel(
        id=task.id,
        version=task.version,
        tenant_id=task.tenant_id,
        asset_id=task.asset_id,
        asset_version=task.asset_version,
        proposal_id=task.proposal_id,
        classification_run_id=task.classification_run_id,
        input_fingerprint=task.input_fingerprint,
        evidence_fingerprint=task.evidence_fingerprint,
        review_type=task.review_type.value,
        reason_codes=list(task.reason_codes),
        primary_reason_code=task.primary_reason_code,
        required_domain=task.required_domain,
        required_role=task.required_role.value,
        required_approval_count=task.required_approval_count,
        priority=task.priority.value,
        status=task.status.value,
        assignment_status=task.assignment_status.value,
        claimed_by=task.claimed_by,
        claimed_at=task.claimed_at,
        sla_due_at=task.sla_due_at,
        sla_status=task.sla_status.value,
        quorum_status=task.quorum_status.value,
        policy_version=task.policy_version,
        correlation_id=task.correlation_id,
        causation_id=task.causation_id,
        idempotency_key=task.idempotency_key,
        created_at=task.created_at,
    )


def _publication_from_model(row: PublicationModel) -> Publication:
    return Publication(
        id=row.id,
        tenant_id=row.tenant_id,
        asset_id=row.asset_id,
        asset_version=row.asset_version,
        desired_catalog_version=row.desired_catalog_version,
        mapping_version=row.mapping_version,
        projection_fingerprint=row.projection_fingerprint,
        status=PublicationStatus(row.status),
        attempt_count=row.attempt_count,
        catalog_ref=row.catalog_ref,
        external_id=row.external_id,
        external_version=row.external_version,
        etag=row.etag,
        processing_plan_id=row.processing_plan_id,
        processing_plan_version=row.processing_plan_version,
        error_code=row.error_code,
        correlation_id=row.correlation_id,
        idempotency_key=row.idempotency_key,
        expected_asset_version=row.expected_asset_version,
        actor_id=row.actor_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _publication_outbox_from_model(row: PublicationOutboxEventModel) -> PublicationOutboxEvent:
    return PublicationOutboxEvent(
        event_id=row.event_id,
        event_type=row.event_type,
        tenant_id=row.tenant_id,
        publication_id=row.publication_id,
        payload=dict(row.payload or {}),
        correlation_id=row.correlation_id,
        occurred_at=row.occurred_at,
        state=OutboxState(row.state),
        schema_version=row.schema_version,
    )


def _processing_plan_from_model(row: ProcessingPlanModel) -> ProcessingPlan:
    stored = dict(row.catalog_ref or {})
    pii = tuple(str(item) for item in (stored.pop("pii_summary", None) or ()))
    gates = tuple(
        {str(key): str(value) for key, value in item.items()}
        for item in (stored.pop("quality_gates", None) or ())
        if isinstance(item, dict)
    )
    processors = row.recommended_processors or ()
    return ProcessingPlan(
        processing_plan_id=row.processing_plan_id,
        processing_plan_version=row.processing_plan_version,
        schema_version=row.schema_version,
        tenant_id=row.tenant_id,
        asset_id=row.asset_id,
        asset_version=row.asset_version,
        asset_type=row.asset_type,
        trust_state=CatalogTrustState(row.trust_state),
        catalog_ref=stored or None,
        created_at=row.created_at,
        correlation_id=row.correlation_id,
        plan_fingerprint=row.plan_fingerprint,
        status=ProcessingPlanStatus(row.status),
        source_id=row.source_id,
        source_type=row.source_type,
        raw_reference=row.raw_reference,
        recommended_processors=tuple(str(item) for item in processors),
        pii_summary=pii,
        quality_gates=gates,
    )


def _publication_model(publication: Publication) -> PublicationModel:
    return PublicationModel(
        id=publication.id,
        tenant_id=publication.tenant_id,
        asset_id=publication.asset_id,
        asset_version=publication.asset_version,
        desired_catalog_version=publication.desired_catalog_version,
        mapping_version=publication.mapping_version,
        projection_fingerprint=publication.projection_fingerprint,
        status=publication.status.value,
        attempt_count=publication.attempt_count,
        catalog_ref=publication.catalog_ref,
        external_id=publication.external_id,
        external_version=publication.external_version,
        etag=publication.etag,
        processing_plan_id=publication.processing_plan_id,
        processing_plan_version=publication.processing_plan_version,
        error_code=publication.error_code,
        correlation_id=publication.correlation_id,
        idempotency_key=publication.idempotency_key,
        expected_asset_version=publication.expected_asset_version,
        actor_id=publication.actor_id,
        created_at=publication.created_at,
        updated_at=publication.updated_at,
    )


def _verified_record(row: VerifiedAnnotationModel) -> dict[str, object]:
    return {
        "annotation_id": row.id,
        "annotation_version": row.annotation_version,
        "tenant_id": row.tenant_id,
        "asset_id": row.asset_id,
        "asset_version": row.asset_version,
        "target_level": row.target_level,
        "field_name": row.field_name,
        "target_field_path": row.field_name or "",
        "annotation_type": row.annotation_type,
        "claim_type": row.annotation_type,
        "verified_value": row.verified_value,
        "proposed_value": row.verified_value,
        "controlled_ref": row.controlled_ref,
        "term_id": row.controlled_ref,
        "status": row.status,
        "proposal_id": row.proposal_id,
        "claim_id": row.claim_id,
        "decision_id": row.decision_id,
        "evidence_ids": tuple(row.evidence_ids or ()),
        "verified_at": row.verified_at,
        "policy_version": row.policy_version,
        "effective": row.effective,
    }


class SqlCatalogRepository:
    """Create short-lived sessions and commit or roll back exactly once."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @contextmanager
    def transaction(self) -> Iterator[SqlCatalogUnitOfWork]:
        session = self._session_factory()
        try:
            yield SqlCatalogUnitOfWork(session)
            session.commit()
        except IntegrityError:
            session.rollback()
            raise ConflictError("Catalog state conflicts with existing data") from None
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
