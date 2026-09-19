"""Tenant-scoped source registry queries and public projections."""

from __future__ import annotations

from typing import Literal, cast
from uuid import UUID

from data_platform.layer1.application.ports.catalog import (
    CatalogRepository,
    F002CatalogUnitOfWork,
)
from data_platform.layer1.contracts.assets import (
    AssetDetail,
    AssetSummary,
)
from data_platform.layer1.contracts.assets import (
    AssetRelationship as AssetRelationshipContract,
)
from data_platform.layer1.contracts.assets import (
    DeclaredTypeIdentity as DeclaredTypeIdentityContract,
)
from data_platform.layer1.contracts.assets import (
    ExternalIdentity as ExternalIdentityContract,
)
from data_platform.layer1.contracts.assets import (
    MetadataDiff as MetadataDiffContract,
)
from data_platform.layer1.contracts.assets import (
    MetadataVersion as MetadataVersionContract,
)
from data_platform.layer1.contracts.assets import (
    SchemaField as SchemaFieldContract,
)
from data_platform.layer1.contracts.errors import InternalLayer1Error, ResourceNotFoundError
from data_platform.layer1.contracts.operations import (
    ConnectionTestResult,
    DiscoveryResult,
    OperationFailure,
)
from data_platform.layer1.contracts.operations import (
    OperationRun as OperationRunContract,
)
from data_platform.layer1.contracts.sources import (
    DiscoveryScopeView,
    ScopeRuleContract,
    SourceConfigurationView,
    SourceDetail,
    SourceSummary,
)
from data_platform.layer1.contracts.v2.assets import (
    AssetDetailV2,
    AssetIssueV2,
    AssetSummaryV2,
    MetadataVersionV2,
    asset_issue_v2,
    asset_summary_v2,
    metadata_version_v2,
)
from data_platform.layer1.contracts.v2.operations import OperationRunV2
from data_platform.layer1.contracts.v2.sources import SourceDetailV2, SourceSummaryV2
from data_platform.layer1.contracts.v3.assets import (
    AssetDetailV3,
    AssetIssueV3,
    AssetSummaryV3,
    MetadataChangeV3,
    MetadataVersionV3,
    VersionComparisonV3,
    asset_detail_v3,
    asset_issue_v3,
    asset_summary_v3,
    metadata_version_v3,
)
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.layer1.contracts.v3.sources import SourceDetailV3, SourceSummaryV3
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalCapabilityMetadata,
    CanonicalFileMetadata,
    CanonicalMetadata,
    DataAsset,
    ExternalIdentity,
    MetadataVersion,
    ObservationStatus,
    ToolExecutionPolicy,
    ToolRiskClassification,
    ValidationStatus,
    diff_canonical_capability_metadata,
    diff_canonical_file_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType, as_legacy_operation
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration, SourceType
from data_platform.shared.contracts.access import AccessContext

AssetTypeFilter = Literal["TABLE", "VIEW"]
ObservationStatusFilter = Literal["ACTIVE", "NOT_OBSERVED"]
AssetTypeFilterV2 = Literal["TABLE", "VIEW", "PDF_DOCUMENT"]
ValidationStatusFilter = Literal["VALID", "ENCRYPTED", "INVALID", "CORRUPTED", "UNREADABLE"]


def source_summary(source: RegisteredSource) -> SourceSummary:
    return SourceSummary(
        source_id=source.id,
        name=source.display_name,
        source_type=cast(Literal["POSTGRESQL"], source.source_type.value),
        lifecycle=source.lifecycle.value,
        health=source.health.value,
        configuration_version=source.current_configuration_version,
        scope_version=source.current_scope_version,
        latest_connection_run_id=source.latest_connection_run_id,
        latest_discovery_run_id=source.latest_discovery_run_id,
        created_at=source.first_created_at,
        updated_at=source.updated_at,
    )


def source_detail(
    source: RegisteredSource,
    configuration: SourceConfiguration,
    scope: DiscoveryScope,
) -> SourceDetail:
    return SourceDetail(
        source=source_summary(source),
        description=source.description,
        configuration=SourceConfigurationView(
            version=configuration.version_number,
            host=configuration.host,
            port=configuration.port,
            database_name=configuration.database_name,
            credential_ref=configuration.credential_ref,
            ssl_mode=configuration.ssl_mode.value,
        ),
        scope=DiscoveryScopeView(
            version=scope.version_number,
            fingerprint=scope.fingerprint,
            rules=tuple(
                ScopeRuleContract(
                    effect=rule.effect.value,
                    schema_pattern=rule.schema_pattern,
                    object_pattern=rule.object_pattern,
                    object_types=tuple(value.value for value in rule.object_types),
                )
                for rule in scope.rules
            ),
        ),
    )


def operation_run_contract(run: OperationRun) -> OperationRunContract:
    result: ConnectionTestResult | DiscoveryResult | None = None
    error: OperationFailure | None = None
    if run.result_summary is not None:
        if run.operation_type is OperationType.CONNECTION_TEST:
            result = ConnectionTestResult.model_validate(run.result_summary)
        else:
            result = DiscoveryResult.model_validate(run.result_summary)
    if run.error_code is not None:
        error = OperationFailure(
            code=run.error_code,
            message=run.error_message or "Operation failed",
            retryable=bool(run.retryable),
        )
    return OperationRunContract(
        run_id=run.id,
        source_id=run.source_id,
        operation=as_legacy_operation(run.operation_type),
        state=cast(Literal["queued", "running", "succeeded", "failed"], run.state.value),
        configuration_version=run.configuration_version,
        scope_version=run.scope_version,
        correlation_id=run.correlation_id,
        attempts=run.execution_attempt_count,
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
        result=result,
        error=error,
    )


def asset_summary(asset: DataAsset) -> AssetSummary:
    identity = asset.external_identity
    if not isinstance(identity, ExternalIdentity):
        raise ResourceNotFoundError("Asset not found")
    return AssetSummary(
        asset_id=asset.id,
        source_id=asset.source_id,
        external_identity=ExternalIdentityContract(
            database_name=identity.database_name,
            schema_name=identity.schema_name,
            object_name=identity.object_name,
        ),
        asset_type=cast(Literal["TABLE", "VIEW"], asset.asset_type.value),
        observation_status=cast(Literal["ACTIVE", "NOT_OBSERVED"], asset.observation_status.value),
        current_version=asset.current_version_number,
        fingerprint=asset.current_fingerprint,
        last_observed_run_id=asset.last_observed_run_id,
    )


def metadata_version_contract(version: MetadataVersion) -> MetadataVersionContract:
    metadata = version.canonical_metadata
    if not isinstance(metadata, CanonicalMetadata):
        raise ResourceNotFoundError("Asset not found")
    return MetadataVersionContract(
        version_id=version.id,
        version_number=version.version_number,
        fingerprint=version.fingerprint,
        creating_run_id=version.creating_run_id,
        observed_at=version.observed_at,
        object_comment=metadata.object_comment,
        fields=tuple(
            SchemaFieldContract(
                name=field.name,
                ordinal_position=field.ordinal_position,
                source_datatype=field.source_datatype,
                declared_type_identity=DeclaredTypeIdentityContract(
                    schema_name=field.declared_type_identity.schema_name,
                    type_name=field.declared_type_identity.type_name,
                    category=field.declared_type_identity.category,
                ),
                canonical_datatype=field.canonical_datatype.value,
                nullable=field.nullable,
                primary_key_ordinal=field.primary_key_ordinal,
                safe_default_expression=field.safe_default_expression,
                comment=field.comment,
            )
            for field in metadata.fields
        ),
        relationships=tuple(
            AssetRelationshipContract(
                relationship_type=relationship.relationship_type.value,
                source_columns=relationship.source_columns,
                target=ExternalIdentityContract(
                    database_name=relationship.target.database_name,
                    schema_name=relationship.target.schema_name,
                    object_name=relationship.target.object_name,
                ),
                target_columns=relationship.target_columns,
                resolution_status=relationship.resolution_status.value,
                target_asset_id=relationship.target_asset_id,
            )
            for relationship in metadata.relationships
        ),
        diff=tuple(
            MetadataDiffContract(
                change_type=cast(
                    Literal[
                        "FIELD_ADDED",
                        "FIELD_REMOVED",
                        "FIELD_TYPE_CHANGED",
                        "FIELD_NULLABILITY_CHANGED",
                        "PRIMARY_KEY_CHANGED",
                        "FOREIGN_KEY_CHANGED",
                    ],
                    item.change_type.value,
                ),
                subject=item.subject,
                before=item.before,
                after=item.after,
            )
            for item in version.structured_diff
        ),
    )


class ListSources:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, context: AccessContext) -> tuple[SourceSummary, ...]:
        with self._repository.transaction() as unit:
            return tuple(
                source_summary(source)
                for source in unit.list_sources(context.tenant_id)
                if source.source_type is SourceType.POSTGRESQL
            )


class ListSourcesV2:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_type: SourceType | None = None,
    ) -> tuple[SourceSummaryV2, ...]:
        with self._repository.transaction() as unit:
            return tuple(
                SourceSummaryV2.from_domain(source)
                for source in unit.list_sources(context.tenant_id)
                if source.source_type in {SourceType.POSTGRESQL, SourceType.PDF_COLLECTION}
                and (source_type is None or source.source_type is source_type)
            )


class GetSource:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, source_id: UUID, context: AccessContext) -> SourceDetail:
        with self._repository.transaction() as unit:
            source = unit.get_source(context.tenant_id, source_id)
            if source is None or source.source_type is not SourceType.POSTGRESQL:
                raise ResourceNotFoundError("Source not found")
            configuration = unit.get_configuration(
                context.tenant_id, source.id, source.current_configuration_version
            )
            scope = unit.get_scope(context.tenant_id, source.id, source.current_scope_version)
            if not isinstance(configuration, SourceConfiguration) or not isinstance(
                scope, DiscoveryScope
            ):
                raise InternalLayer1Error("Source registry is incomplete")
            return source_detail(source, configuration, scope)


class GetSourceV2:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, source_id: UUID, context: AccessContext) -> SourceDetailV2:
        with self._repository.transaction() as unit:
            source = unit.get_source(context.tenant_id, source_id)
            if source is None or source.source_type not in {
                SourceType.POSTGRESQL,
                SourceType.PDF_COLLECTION,
            }:
                raise ResourceNotFoundError("Source not found")
            configuration = unit.get_configuration(
                context.tenant_id, source.id, source.current_configuration_version
            )
            scope = unit.get_scope(context.tenant_id, source.id, source.current_scope_version)
            if configuration is None or scope is None:
                raise InternalLayer1Error("Source registry is incomplete")
            return SourceDetailV2.from_domain(source, configuration, scope)


class GetOperationRun:
    """Return one operation without allowing cross-tenant discovery."""

    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, run_id: UUID, context: AccessContext) -> OperationRunContract:
        with self._repository.transaction() as unit:
            run = unit.get_operation(context.tenant_id, run_id)
            if run is None:
                raise ResourceNotFoundError("Operation run not found")
            return operation_run_contract(run)


class GetOperationRunV2:
    """Return one operation run formatted for the v2 contract."""

    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, run_id: UUID, context: AccessContext) -> OperationRunV2:
        with self._repository.transaction() as unit:
            run = unit.get_operation(context.tenant_id, run_id)
            if run is None:
                raise ResourceNotFoundError("Operation run not found")
            source = unit.get_source(context.tenant_id, run.source_id)
            if source is None or source.source_type not in {
                SourceType.POSTGRESQL,
                SourceType.PDF_COLLECTION,
            }:
                raise ResourceNotFoundError("Operation run not found")
            return OperationRunV2.from_domain(run)


class ListDataAssets:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_id: UUID | None = None,
        asset_type: AssetTypeFilter | None = None,
        observation_status: ObservationStatusFilter | None = None,
    ) -> tuple[AssetSummary, ...]:
        with self._repository.transaction() as unit:
            assets = unit.list_assets(
                context.tenant_id,
                source_id,
                AssetType(asset_type) if asset_type is not None else None,
                (ObservationStatus(observation_status) if observation_status is not None else None),
            )
            return tuple(
                asset_summary(asset)
                for asset in assets
                if asset.asset_type in {AssetType.TABLE, AssetType.VIEW}
            )


class GetDataAsset:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, asset_id: UUID, context: AccessContext) -> AssetDetail:
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None or asset.asset_type not in {AssetType.TABLE, AssetType.VIEW}:
                raise ResourceNotFoundError("Asset not found")
            version = unit.get_current_version(
                context.tenant_id, asset.id, asset.current_metadata_version_id
            )
            if version is None:
                raise InternalLayer1Error("Asset catalog is incomplete")
            return AssetDetail(
                asset=asset_summary(asset),
                first_seen_at=asset.first_seen_at,
                last_observed_at=asset.last_observed_at,
                metadata=metadata_version_contract(version),
            )


class ListAssetVersions:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self, asset_id: UUID, context: AccessContext
    ) -> tuple[MetadataVersionContract, ...]:
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None or asset.asset_type not in {AssetType.TABLE, AssetType.VIEW}:
                raise ResourceNotFoundError("Asset not found")
            return tuple(
                metadata_version_contract(version)
                for version in unit.list_versions(context.tenant_id, asset_id)
            )


class ListDataAssetsV2:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_id: UUID | None = None,
        asset_type: AssetTypeFilterV2 | None = None,
        observation_status: ObservationStatusFilter | None = None,
        validation_status: ValidationStatusFilter | None = None,
    ) -> tuple[AssetSummaryV2, ...]:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            assets = unit.list_assets(
                context.tenant_id,
                source_id,
                AssetType(asset_type) if asset_type else None,
                ObservationStatus(observation_status) if observation_status else None,
                ValidationStatus(validation_status) if validation_status else None,
            )
            return tuple(
                asset_summary_v2(asset)
                for asset in assets
                if asset.asset_type in {AssetType.TABLE, AssetType.VIEW, AssetType.PDF_DOCUMENT}
            )


class GetDataAssetV2:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, asset_id: UUID, context: AccessContext) -> AssetDetailV2:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None or asset.asset_type not in {
                AssetType.TABLE,
                AssetType.VIEW,
                AssetType.PDF_DOCUMENT,
            }:
                raise ResourceNotFoundError("Asset not found")
            version = unit.get_current_version(
                context.tenant_id, asset.id, asset.current_metadata_version_id
            )
            if version is None:
                raise InternalLayer1Error("Asset catalog is incomplete")
            issues = unit.list_asset_issues(context.tenant_id, asset_id=asset.id)
            return AssetDetailV2(
                asset=asset_summary_v2(asset),
                first_seen_at=asset.first_seen_at,
                last_observed_at=asset.last_observed_at,
                metadata=metadata_version_v2(version),
                recent_issues=tuple(asset_issue_v2(issue) for issue in issues[:20]),
            )


class ListAssetVersionsV2:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, asset_id: UUID, context: AccessContext) -> tuple[MetadataVersionV2, ...]:
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None or asset.asset_type not in {
                AssetType.TABLE,
                AssetType.VIEW,
                AssetType.PDF_DOCUMENT,
            }:
                raise ResourceNotFoundError("Asset not found")
            return tuple(
                metadata_version_v2(version)
                for version in sorted(
                    unit.list_versions(context.tenant_id, asset_id),
                    key=lambda item: (item.version_number, item.created_at, item.id),
                    reverse=True,
                )
            )


class ListAssetIssuesV2:
    """List safe per-file issues through the tenant-scoped catalog boundary."""

    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_id: UUID | None = None,
        run_id: UUID | None = None,
        asset_id: UUID | None = None,
    ) -> tuple[AssetIssueV2, ...]:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            return tuple(
                asset_issue_v2(issue)
                for issue in unit.list_asset_issues(
                    context.tenant_id,
                    source_id=source_id,
                    run_id=run_id,
                    asset_id=asset_id,
                )
                if issue.subject is None or issue.subject.kind == "DOCUMENT"
            )


class ListSourcesV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_type: SourceType | None = None,
    ) -> tuple[SourceSummaryV3, ...]:
        with self._repository.transaction() as unit:
            return tuple(
                SourceSummaryV3.from_domain(source)
                for source in unit.list_sources(context.tenant_id)
                if source_type is None or source.source_type is source_type
            )


class GetSourceV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, source_id: UUID, context: AccessContext) -> SourceDetailV3:
        with self._repository.transaction() as unit:
            source = unit.get_source(context.tenant_id, source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            configuration = unit.get_configuration(
                context.tenant_id, source.id, source.current_configuration_version
            )
            scope = unit.get_scope(context.tenant_id, source.id, source.current_scope_version)
            if configuration is None or scope is None:
                raise InternalLayer1Error("Source registry is incomplete")
            return SourceDetailV3.from_domain(source, configuration, scope)


class GetOperationRunV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, run_id: UUID, context: AccessContext) -> OperationRunV3:
        with self._repository.transaction() as unit:
            run = unit.get_operation(context.tenant_id, run_id)
            if run is None:
                raise ResourceNotFoundError("Operation run not found")
            return OperationRunV3.from_domain(run)


class ListDataAssetsV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_id: UUID | None = None,
        asset_type: AssetType | None = None,
        observation_status: ObservationStatus | None = None,
        tool_risk: ToolRiskClassification | None = None,
        execution_policy: ToolExecutionPolicy | None = None,
    ) -> tuple[AssetSummaryV3, ...]:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            return tuple(
                asset_summary_v3(asset)
                for asset in unit.list_assets(
                    context.tenant_id,
                    source_id,
                    asset_type,
                    observation_status,
                    None,
                    tool_risk,
                    execution_policy,
                )
            )


class GetDataAssetV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, asset_id: UUID, context: AccessContext) -> AssetDetailV3:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None:
                raise ResourceNotFoundError("Asset not found")
            version = unit.get_current_version(
                context.tenant_id, asset.id, asset.current_metadata_version_id
            )
            if version is None:
                raise InternalLayer1Error("Asset metadata is incomplete")
            issues = unit.list_asset_issues(context.tenant_id, asset_id=asset.id)
            return asset_detail_v3(asset, version, tuple(issues))


class ListAssetVersionsV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, asset_id: UUID, context: AccessContext) -> tuple[MetadataVersionV3, ...]:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None:
                raise ResourceNotFoundError("Asset not found")
            return tuple(
                metadata_version_v3(version)
                for version in sorted(
                    unit.list_versions(context.tenant_id, asset_id),
                    key=lambda item: (item.version_number, item.created_at, item.id),
                    reverse=True,
                )
            )


class CompareAssetVersionsV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        asset_id: UUID,
        context: AccessContext,
        *,
        from_version: int,
        to_version: int,
    ) -> VersionComparisonV3:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None:
                raise ResourceNotFoundError("Asset not found")
            versions = {
                version.version_number: version
                for version in unit.list_versions(context.tenant_id, asset_id)
            }
            before = versions.get(from_version)
            after = versions.get(to_version)
            if before is None or after is None:
                raise ResourceNotFoundError("Asset version not found")
            left = before.canonical_metadata
            right = after.canonical_metadata
            if isinstance(left, CanonicalCapabilityMetadata) and isinstance(
                right, CanonicalCapabilityMetadata
            ):
                diffs = diff_canonical_capability_metadata(left, right)
            elif isinstance(left, CanonicalFileMetadata) and isinstance(
                right, CanonicalFileMetadata
            ):
                diffs = diff_canonical_file_metadata(left, right)
            else:
                raise ResourceNotFoundError("Asset versions cannot be compared")
            return VersionComparisonV3(
                asset_id=asset.id,
                from_version=from_version,
                to_version=to_version,
                changes=tuple(
                    MetadataChangeV3(
                        change_type=item.change_type.value,
                        subject=item.subject,
                        before=item.before,
                        after=item.after,
                    )
                    for item in diffs
                ),
            )


class ListAssetIssuesV3:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        context: AccessContext,
        *,
        source_id: UUID | None = None,
        run_id: UUID | None = None,
        asset_id: UUID | None = None,
    ) -> tuple[AssetIssueV3, ...]:
        with self._repository.transaction() as raw_unit:
            unit = cast(F002CatalogUnitOfWork, raw_unit)
            return tuple(
                asset_issue_v3(issue)
                for issue in unit.list_asset_issues(
                    context.tenant_id,
                    source_id=source_id,
                    run_id=run_id,
                    asset_id=asset_id,
                )
            )
