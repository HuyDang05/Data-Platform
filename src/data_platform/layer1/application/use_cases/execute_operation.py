"""Discovery execution from pinned inputs to atomic canonical publication."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from data_platform.layer1.application.ports.catalog import (
    CatalogRepository,
    F002CatalogUnitOfWork,
    F003CatalogUnitOfWork,
)
from data_platform.layer1.application.ports.connector import (
    CapabilityConnector,
    CapabilityDiscoveryIssue,
    CompleteDiscoverySnapshot,
    ConnectorRegistry,
    FileCollectionConnector,
    PostgresqlConnector,
    ScanCounters,
)
from data_platform.layer1.application.ports.credentials import (
    CredentialResolver,
    CredentialResolverRegistry,
    ObjectStoreCredentialResolver,
    ResolvedHttpCredential,
    ResolvedObjectStoreCredential,
    ResolvedPostgresqlCredential,
)
from data_platform.layer1.contracts.errors import (
    CapabilityContractError,
    DependencyUnavailableError,
    InternalLayer1Error,
    Layer1Error,
    Layer1V3ErrorCode,
    MetadataCollectionError,
)
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetIssue,
    CanonicalCapabilityAssetCandidate,
    CanonicalCapabilityMetadata,
    FileExternalIdentity,
    IssueSubject,
    McpResourceIdentity,
    McpToolIdentity,
    canonicalize_capability_metadata,
    canonicalize_file_observations,
    canonicalize_observations,
    external_identity_fingerprint,
    stable_asset_issue_id,
    stable_capability_issue_id,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    DiscoveryScope,
    FileDiscoveryScope,
)
from data_platform.layer1.domain.source import (
    FileCollectionConfiguration,
    ProtocolSourceConfiguration,
    SourceConfiguration,
    SourceType,
)
from data_platform.shared.kernel.clock import Clock
from data_platform.shared.kernel.errors import redact_public_text

DiscoveryExecutionStatus = Literal["succeeded", "failed", "duplicate", "retry", "timed_out"]
ConnectionTestExecutionStatus = Literal["succeeded", "failed", "duplicate", "retry"]


@dataclass(frozen=True, slots=True)
class DiscoveryExecutionOutcome:
    status: DiscoveryExecutionStatus
    run: OperationRun
    effective_result: bool


@dataclass(frozen=True, slots=True)
class ConnectionTestExecutionOutcome:
    status: ConnectionTestExecutionStatus
    run: OperationRun
    effective_result: bool


class ExecuteConnectionTest:
    """Probe one source from the immutable configuration pinned by its claimed run."""

    def __init__(
        self,
        repository: CatalogRepository,
        credential_resolvers: CredentialResolverRegistry,
        connectors: ConnectorRegistry,
        clock: Clock,
        *,
        max_attempts: int = 2,
    ) -> None:
        if max_attempts != 2:
            raise ValueError("connection tests allow exactly two execution attempts")
        self._repository = repository
        self._credentials = credential_resolvers
        self._connectors = connectors
        self._clock = clock
        self._max_attempts = max_attempts

    def execute(
        self, run: OperationRun, *, execution_token: UUID
    ) -> ConnectionTestExecutionOutcome:
        try:
            with self._repository.transaction() as unit:
                source = unit.get_source(run.tenant_id, run.source_id)
                configuration = unit.get_configuration(
                    run.tenant_id, run.source_id, run.configuration_version
                )
                scope = (
                    unit.get_scope(
                        run.tenant_id,
                        run.source_id,
                        source.current_scope_version,
                    )
                    if source is not None
                    else None
                )
            if source is None or configuration is None or scope is None:
                raise InternalLayer1Error("Source operation input is unavailable")

            typed_source = isinstance(source.source_type, SourceType)
            source_type = source.source_type if typed_source else SourceType.POSTGRESQL
            credential = self._credentials.resolve(source_type, configuration.credential_ref)
            connector = self._connectors.resolve(source_type)
            if source_type is SourceType.POSTGRESQL:
                if typed_source and (
                    not isinstance(configuration, SourceConfiguration)
                    or not isinstance(scope, DiscoveryScope)
                ):
                    raise InternalLayer1Error("PostgreSQL operation input is incompatible")
                observation = cast(PostgresqlConnector, connector).test_connection(
                    cast(SourceConfiguration, configuration),
                    cast(ResolvedPostgresqlCredential, credential),
                    cast(DiscoveryScope, scope),
                    deadline_at=run.deadline_at,
                )
                result: dict[str, object] = {
                    "connected": True,
                    "database_name": observation.database_name,
                    "server_version": observation.server_version or "unknown",
                    "tested_at": observation.tested_at.isoformat(),
                }
            elif source_type is SourceType.PDF_COLLECTION:
                if not isinstance(configuration, FileCollectionConfiguration) or not isinstance(
                    scope, FileDiscoveryScope
                ):
                    raise InternalLayer1Error("File collection operation input is incompatible")
                file_observation = cast(FileCollectionConnector, connector).test_connection(
                    configuration,
                    cast(ResolvedObjectStoreCredential, credential),
                    scope,
                    deadline_at=run.deadline_at,
                )
                result = {
                    "connected": True,
                    "bucket": file_observation.bucket,
                    "root_prefix": file_observation.root_prefix,
                    "read_verification": file_observation.read_verification,
                    "tested_at": file_observation.tested_at.isoformat(),
                }
            elif source_type in {SourceType.REST_API, SourceType.MCP}:
                if not isinstance(configuration, ProtocolSourceConfiguration) or not isinstance(
                    scope, CapabilityDiscoveryScope
                ):
                    raise InternalLayer1Error("Capability operation input is incompatible")
                capability_observation = cast(CapabilityConnector, connector).test_connection(
                    configuration,
                    cast(ResolvedHttpCredential, credential),
                    scope,
                    deadline_at=run.deadline_at,
                )
                result = {
                    "connected": True,
                    "tested_at": capability_observation.tested_at.isoformat(),
                    "profile": capability_observation.profile,
                    "server_identity": capability_observation.server_identity,
                }
            else:
                raise InternalLayer1Error("Source connector is not supported")

            completed_at = self._clock.now()
            if completed_at >= run.deadline_at:
                raise DependencyUnavailableError("Connection test deadline was exceeded")
            with self._repository.transaction() as unit:
                effective = unit.complete_connection_success(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    result=result,
                    now=completed_at,
                )
            return ConnectionTestExecutionOutcome(
                "succeeded" if effective else "duplicate", run, effective
            )
        except Layer1Error as error:
            return self._handle_error(run, execution_token, error)
        except Exception:
            return self._handle_error(run, execution_token, InternalLayer1Error())

    def _handle_error(
        self,
        run: OperationRun,
        execution_token: UUID,
        error: Layer1Error,
    ) -> ConnectionTestExecutionOutcome:
        now = self._clock.now()
        if (
            error.retryable
            and run.execution_attempt_count < self._max_attempts
            and now < run.deadline_at
        ):
            with self._repository.transaction() as unit:
                requeued = unit.requeue_operation(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    now=now,
                )
            return ConnectionTestExecutionOutcome(
                "retry" if requeued else "duplicate", run, requeued
            )
        with self._repository.transaction() as unit:
            effective = unit.complete_connection_failure(
                run.tenant_id,
                run.id,
                execution_token=execution_token,
                expected_row_version=run.row_version,
                code=error.code,
                message=error.message,
                retryable=False,
                now=now,
            )
        return ConnectionTestExecutionOutcome(
            "failed" if effective else "duplicate", run, effective
        )


class ExecuteDiscovery:
    """Execute one already-claimed discovery without leaking infrastructure details."""

    def __init__(
        self,
        repository: CatalogRepository,
        credential_resolver: CredentialResolver,
        connector: PostgresqlConnector,
        clock: Clock,
        *,
        max_attempts: int = 2,
    ) -> None:
        if max_attempts != 2:
            raise ValueError("discovery allows exactly two execution attempts")
        self._repository = repository
        self._credentials = credential_resolver
        self._connector = connector
        self._clock = clock
        self._max_attempts = max_attempts

    def execute(self, run: OperationRun, *, execution_token: UUID) -> DiscoveryExecutionOutcome:
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
        ):
            return DiscoveryExecutionOutcome("duplicate", run, False)
        try:
            with self._repository.transaction() as unit:
                source = unit.get_source(run.tenant_id, run.source_id)
                configuration = unit.get_configuration(
                    run.tenant_id, run.source_id, run.configuration_version
                )
                scope = (
                    unit.get_scope(
                        run.tenant_id,
                        run.source_id,
                        run.scope_version,
                    )
                    if run.scope_version is not None
                    else None
                )
            if (
                source is None
                or source.source_type is not SourceType.POSTGRESQL
                or not isinstance(configuration, SourceConfiguration)
                or not isinstance(scope, DiscoveryScope)
            ):
                raise InternalLayer1Error("Discovery input is unavailable")
            credential = self._credentials.resolve(configuration.credential_ref)
            try:
                observations = self._connector.collect_metadata(
                    configuration,
                    credential,
                    scope,
                    deadline_at=run.deadline_at,
                )
            except Layer1Error:
                raise
            except Exception:
                raise MetadataCollectionError() from None
            if self._clock.now() >= run.deadline_at:
                raise DependencyUnavailableError("Discovery deadline was exceeded")
            try:
                candidates = canonicalize_observations(
                    run.tenant_id, run.source_id, tuple(observations)
                )
            except (TypeError, ValueError):
                raise MetadataCollectionError("Technical metadata normalization failed") from None
            try:
                with self._repository.transaction() as unit:
                    terminal = unit.publish_discovery(
                        run.tenant_id,
                        run.id,
                        execution_token=execution_token,
                        expected_row_version=run.row_version,
                        candidates=candidates,
                        now=self._clock.now(),
                    )
            except Layer1Error:
                raise
            except Exception:
                raise InternalLayer1Error("Canonical metadata publication failed") from None
            if terminal is None:
                return DiscoveryExecutionOutcome("duplicate", run, False)
            return DiscoveryExecutionOutcome("succeeded", terminal, True)
        except Layer1Error as error:
            return self._handle_error(run, execution_token, error)

    def _handle_error(
        self,
        run: OperationRun,
        execution_token: UUID,
        error: Layer1Error,
    ) -> DiscoveryExecutionOutcome:
        now = self._clock.now()
        if (
            error.retryable
            and run.execution_attempt_count < self._max_attempts
            and now < run.deadline_at
        ):
            with self._repository.transaction() as unit:
                requeued = unit.requeue_operation(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    now=now,
                )
            if requeued:
                return DiscoveryExecutionOutcome("retry", run, True)
            return DiscoveryExecutionOutcome("duplicate", run, False)
        with self._repository.transaction() as unit:
            effective = unit.complete_discovery_failure(
                run.tenant_id,
                run.id,
                execution_token=execution_token,
                expected_row_version=run.row_version,
                code=error.code,
                message=error.message,
                retryable=False,
                now=now,
            )
        return DiscoveryExecutionOutcome(
            "failed" if effective else "duplicate",
            run,
            effective,
        )


class ExecuteFileDiscovery:
    """Collect and atomically publish one pinned PDF collection snapshot."""

    def __init__(
        self,
        repository: CatalogRepository,
        credential_resolver: ObjectStoreCredentialResolver,
        connector: FileCollectionConnector,
        clock: Clock,
        *,
        max_attempts: int = 2,
    ) -> None:
        if max_attempts != 2:
            raise ValueError("discovery allows exactly two execution attempts")
        self._repository = repository
        self._credentials = credential_resolver
        self._connector = connector
        self._clock = clock
        self._max_attempts = max_attempts

    def execute(self, run: OperationRun, *, execution_token: UUID) -> DiscoveryExecutionOutcome:
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
        ):
            return DiscoveryExecutionOutcome("duplicate", run, False)
        try:
            with self._repository.transaction() as unit:
                source = unit.get_source(run.tenant_id, run.source_id)
                configuration = unit.get_configuration(
                    run.tenant_id, run.source_id, run.configuration_version
                )
                scope = (
                    unit.get_scope(run.tenant_id, run.source_id, run.scope_version)
                    if run.scope_version is not None
                    else None
                )
            if (
                source is None
                or source.source_type is not SourceType.PDF_COLLECTION
                or not isinstance(configuration, FileCollectionConfiguration)
                or not isinstance(scope, FileDiscoveryScope)
            ):
                raise InternalLayer1Error("PDF discovery input is unavailable")
            credential = self._credentials.resolve(configuration.credential_ref)
            try:
                scan = self._connector.collect_metadata(
                    configuration,
                    credential,
                    scope,
                    deadline_at=run.deadline_at,
                )
                if not scan.is_complete:
                    raise MetadataCollectionError("PDF collection listing was incomplete")
                candidates = canonicalize_file_observations(
                    run.tenant_id, run.source_id, list(scan.observations)
                )
            except Layer1Error:
                raise
            except (TypeError, ValueError):
                raise MetadataCollectionError("PDF metadata normalization failed") from None
            except Exception:
                raise MetadataCollectionError() from None
            completed_at = self._clock.now()
            if completed_at >= run.deadline_at:
                raise DependencyUnavailableError("Discovery deadline was exceeded")
            candidates_by_path = {
                candidate.metadata.identity.relative_path: candidate for candidate in candidates
            }
            issues = tuple(
                AssetIssue(
                    id=stable_asset_issue_id(
                        run.tenant_id,
                        run.id,
                        FileExternalIdentity(item.relative_path),
                        item.code,
                    ),
                    tenant_id=run.tenant_id,
                    source_id=run.source_id,
                    run_id=run.id,
                    asset_id=(
                        candidates_by_path[item.relative_path].asset_id
                        if item.relative_path in candidates_by_path
                        else None
                    ),
                    metadata_version_id=None,
                    canonical_path=item.relative_path,
                    path_fingerprint=external_identity_fingerprint(
                        FileExternalIdentity(item.relative_path)
                    ),
                    code=item.code,
                    severity=item.severity,
                    safe_message=item.safe_message,
                    retryable=item.retryable,
                    occurred_at=completed_at,
                )
                for item in scan.issues
            )
            present_fingerprints = frozenset(
                {candidate.external_identity_fingerprint for candidate in candidates}
                | {
                    external_identity_fingerprint(FileExternalIdentity(relative_path))
                    for relative_path in scan.present_relative_paths
                }
            )
            inconclusive_fingerprints = frozenset(
                external_identity_fingerprint(FileExternalIdentity(relative_path))
                for relative_path in scan.inconclusive_relative_paths
            )
            conclusive_candidate_count = len(candidates)
            inconclusive_only_count = len(
                inconclusive_fingerprints
                - {candidate.external_identity_fingerprint for candidate in candidates}
            )
            snapshot = CompleteDiscoverySnapshot(
                source_type=SourceType.PDF_COLLECTION,
                configuration_version=run.configuration_version,
                scope_version=cast(int, run.scope_version),
                candidates=candidates,
                issues=issues,
                present_identity_fingerprints=present_fingerprints,
                inconclusive_identity_fingerprints=inconclusive_fingerprints,
                scan_counters=ScanCounters(
                    examined_count=scan.examined_count,
                    in_scope_count=scan.in_scope_count,
                    candidate_count=conclusive_candidate_count + inconclusive_only_count,
                    added_count=conclusive_candidate_count,
                    unchanged_count=0,
                    changed_count=0,
                    reactivated_count=0,
                    inconclusive_count=inconclusive_only_count,
                    missing_count=0,
                    skipped_non_pdf_count=scan.skipped_non_pdf_count,
                    warning_count=scan.warning_count,
                    invalid_count=scan.invalid_count,
                    failed_item_count=scan.failed_item_count,
                ),
                completed_at=completed_at,
            )
            with self._repository.transaction() as raw_unit:
                unit = cast(F002CatalogUnitOfWork, raw_unit)
                terminal = unit.publish_file_discovery(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    snapshot=snapshot,
                    now=completed_at,
                )
            if terminal is None:
                return DiscoveryExecutionOutcome("duplicate", run, False)
            return DiscoveryExecutionOutcome("succeeded", terminal, True)
        except Layer1Error as error:
            return self._handle_error(run, execution_token, error)

    def _handle_error(
        self, run: OperationRun, execution_token: UUID, error: Layer1Error
    ) -> DiscoveryExecutionOutcome:
        now = self._clock.now()
        if (
            error.retryable
            and run.execution_attempt_count < self._max_attempts
            and now < run.deadline_at
        ):
            with self._repository.transaction() as unit:
                effective = unit.requeue_operation(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    now=now,
                )
            return DiscoveryExecutionOutcome("retry" if effective else "duplicate", run, effective)
        with self._repository.transaction() as unit:
            effective = unit.complete_discovery_failure(
                run.tenant_id,
                run.id,
                execution_token=execution_token,
                expected_row_version=run.row_version,
                code=error.code,
                message=error.message,
                retryable=False,
                now=now,
            )
        return DiscoveryExecutionOutcome("failed" if effective else "duplicate", run, effective)


class ExecuteCapabilityDiscovery:
    """Collect and atomically publish one pinned REST or MCP complete snapshot."""

    def __init__(
        self,
        repository: CatalogRepository,
        credential_resolver: CredentialResolverRegistry,
        connector: CapabilityConnector,
        clock: Clock,
        *,
        max_attempts: int = 2,
    ) -> None:
        if max_attempts != 2:
            raise ValueError("discovery allows exactly two execution attempts")
        self._repository = repository
        self._credentials = credential_resolver
        self._connector = connector
        self._clock = clock
        self._max_attempts = max_attempts

    def execute(self, run: OperationRun, *, execution_token: UUID) -> DiscoveryExecutionOutcome:
        if (
            run.operation_type is not OperationType.DISCOVERY
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
        ):
            return DiscoveryExecutionOutcome("duplicate", run, False)
        try:
            with self._repository.transaction() as unit:
                source = unit.get_source(run.tenant_id, run.source_id)
                configuration = unit.get_configuration(
                    run.tenant_id, run.source_id, run.configuration_version
                )
                scope = (
                    unit.get_scope(run.tenant_id, run.source_id, run.scope_version)
                    if run.scope_version is not None
                    else None
                )
            if (
                source is None
                or source.source_type not in {SourceType.REST_API, SourceType.MCP}
                or not isinstance(configuration, ProtocolSourceConfiguration)
                or not isinstance(scope, CapabilityDiscoveryScope)
            ):
                raise InternalLayer1Error("Capability discovery input is unavailable")
            credential = self._credentials.resolve(source.source_type, configuration.credential_ref)
            try:
                scan = self._connector.collect_metadata(
                    configuration,
                    cast(ResolvedHttpCredential, credential),
                    scope,
                    deadline_at=run.deadline_at,
                )
            except Layer1Error:
                raise
            except Exception:
                raise MetadataCollectionError() from None
            if not scan.is_complete:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.DISCOVERY_INCOMPLETE,
                    "Capability listing was incomplete",
                )
            completed_at = self._clock.now()
            if completed_at >= run.deadline_at:
                raise DependencyUnavailableError("Discovery deadline was exceeded")
            candidates: list[CanonicalCapabilityAssetCandidate] = []
            for observation in scan.observations:
                if isinstance(observation, CanonicalCapabilityAssetCandidate):
                    candidates.append(observation)
                    continue
                if isinstance(observation, CanonicalCapabilityMetadata):
                    from data_platform.layer1.domain.tool_policy import apply_mcp_tool_policy

                    observation = apply_mcp_tool_policy(observation)  # type: ignore[assignment]
                    if not isinstance(observation, CanonicalCapabilityMetadata):
                        raise MetadataCollectionError("Capability metadata normalization failed")
                    candidates.append(
                        canonicalize_capability_metadata(run.tenant_id, run.source_id, observation)
                    )
                    continue
                raise MetadataCollectionError("Capability metadata normalization failed")
            issues = tuple(
                _capability_issue(run, item, completed_at, candidates) for item in scan.issues
            )
            snapshot = CompleteDiscoverySnapshot(
                source_type=source.source_type,
                configuration_version=run.configuration_version,
                scope_version=cast(int, run.scope_version),
                candidates=tuple(candidates),
                issues=issues,
                present_identity_fingerprints=frozenset(
                    candidate.external_identity_fingerprint for candidate in candidates
                ),
                inconclusive_identity_fingerprints=frozenset(),
                scan_counters=ScanCounters(
                    examined_count=scan.examined_count,
                    in_scope_count=scan.included_count,
                    candidate_count=len(candidates),
                    added_count=len(candidates),
                    unchanged_count=0,
                    changed_count=0,
                    reactivated_count=0,
                    inconclusive_count=0,
                    missing_count=0,
                    skipped_non_pdf_count=0,
                    warning_count=scan.warning_count,
                    invalid_count=scan.invalid_count,
                    failed_item_count=0,
                ),
                completed_at=completed_at,
                profile=configuration.profile,
                raw_snapshot_ref=scan.raw_snapshot_ref,
                document_checksum=scan.document_checksum,
                service=scan.service,
            )
            with self._repository.transaction() as raw_unit:
                unit = cast(F003CatalogUnitOfWork, raw_unit)
                terminal = unit.publish_complete_discovery(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    snapshot=snapshot,
                    now=completed_at,
                )
            if terminal is None:
                return DiscoveryExecutionOutcome("duplicate", run, False)
            return DiscoveryExecutionOutcome("succeeded", terminal, True)
        except Layer1Error as error:
            return self._handle_error(run, execution_token, error)

    def _handle_error(
        self, run: OperationRun, execution_token: UUID, error: Layer1Error
    ) -> DiscoveryExecutionOutcome:
        now = self._clock.now()
        if (
            error.retryable
            and run.execution_attempt_count < self._max_attempts
            and now < run.deadline_at
        ):
            with self._repository.transaction() as unit:
                effective = unit.requeue_operation(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    now=now,
                )
            return DiscoveryExecutionOutcome("retry" if effective else "duplicate", run, effective)
        if now >= run.deadline_at or "deadline was exceeded" in error.message.lower():
            with self._repository.transaction() as timeout_unit:
                unit = cast(F003CatalogUnitOfWork, timeout_unit)
                effective = unit.complete_discovery_timeout(
                    run.tenant_id,
                    run.id,
                    execution_token=execution_token,
                    expected_row_version=run.row_version,
                    now=now,
                )
            return DiscoveryExecutionOutcome(
                "timed_out" if effective else "duplicate", run, effective
            )
        with self._repository.transaction() as unit:
            effective = unit.complete_discovery_failure(
                run.tenant_id,
                run.id,
                execution_token=execution_token,
                expected_row_version=run.row_version,
                code=error.code,
                message=redact_public_text(error.message),
                retryable=False,
                now=now,
            )
        return DiscoveryExecutionOutcome("failed" if effective else "duplicate", run, effective)


def _capability_issue(
    run: OperationRun,
    item: CapabilityDiscoveryIssue,
    occurred_at: datetime,
    candidates: list[CanonicalCapabilityAssetCandidate],
) -> AssetIssue:
    subject = IssueSubject.create(
        item.subject_kind,
        item.subject_reference,
        item.document_location,
    )
    asset_id = None
    if item.subject_kind == "API_OPERATION":
        parts = item.subject_reference.split(" ", 1)
        if len(parts) == 2:
            method, _path = parts
            for candidate in candidates:
                identity = candidate.metadata.identity
                if isinstance(identity, ApiOperationIdentity) and identity.method == method:
                    asset_id = candidate.asset_id
                    break
    elif item.subject_kind in {"MCP_RESOURCE", "MCP_TEMPLATE", "MCP_TOOL"}:
        for candidate in candidates:
            identity = candidate.metadata.identity
            if (
                isinstance(identity, McpResourceIdentity)
                and identity.uri == item.subject_reference
            ):
                asset_id = candidate.asset_id
                break
            if (
                isinstance(identity, McpToolIdentity)
                and identity.canonical_name == item.subject_reference
            ):
                asset_id = candidate.asset_id
                break
    canonical_path = (
        "openapi.yaml" if item.subject_kind == "DOCUMENT" else item.subject_reference[:1024]
    )
    return AssetIssue(
        id=stable_capability_issue_id(
            run.tenant_id,
            run.id,
            item.subject_kind,
            item.subject_reference,
            item.code,
            item.document_location,
        ),
        tenant_id=run.tenant_id,
        source_id=run.source_id,
        run_id=run.id,
        asset_id=asset_id,
        metadata_version_id=None,
        canonical_path=canonical_path,
        path_fingerprint=subject.fingerprint,
        code=item.code,
        severity=item.severity,
        safe_message=item.safe_message,
        retryable=item.retryable,
        occurred_at=occurred_at,
        subject=subject,
    )
