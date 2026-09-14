"""Tenant-scoped source registry queries and public projections."""

from __future__ import annotations

from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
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
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration
from data_platform.shared.contracts.access import AccessContext


def source_summary(source: RegisteredSource) -> SourceSummary:
    return SourceSummary(
        source_id=source.id,
        name=source.display_name,
        source_type=source.source_type.value,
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
        operation=run.operation_type.value,
        state=run.state.value,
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


class ListSources:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, context: AccessContext) -> tuple[SourceSummary, ...]:
        with self._repository.transaction() as unit:
            return tuple(source_summary(source) for source in unit.list_sources(context.tenant_id))


class GetSource:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, source_id: UUID, context: AccessContext) -> SourceDetail:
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
            return source_detail(source, configuration, scope)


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
