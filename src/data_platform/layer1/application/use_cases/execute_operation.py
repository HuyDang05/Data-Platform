"""Discovery execution from pinned inputs to atomic canonical publication."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import PostgresqlConnector
from data_platform.layer1.application.ports.credentials import CredentialResolver
from data_platform.layer1.contracts.errors import (
    DependencyUnavailableError,
    InternalLayer1Error,
    Layer1Error,
    MetadataCollectionError,
)
from data_platform.layer1.domain.metadata import canonicalize_observations
from data_platform.layer1.domain.operation import OperationRun
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import SourceConfiguration, SourceType
from data_platform.shared.kernel.clock import Clock

DiscoveryExecutionStatus = Literal["succeeded", "failed", "duplicate", "retry"]


@dataclass(frozen=True, slots=True)
class DiscoveryExecutionOutcome:
    status: DiscoveryExecutionStatus
    run: OperationRun
    effective_result: bool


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
