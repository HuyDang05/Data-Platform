"""US2 asynchronous connection lifecycle acceptance tests."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository, OperationClaim
from data_platform.layer1.application.ports.connector import (
    ConnectionTestObservation,
    PostgresqlConnector,
)
from data_platform.layer1.application.ports.credentials import CredentialResolver
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
)
from data_platform.layer1.application.use_cases.start_operation import StartConnectionTest
from data_platform.layer1.application.use_cases.update_source import UpdateSourceConfiguration
from data_platform.layer1.contracts.errors import (
    DependencyUnavailableError,
    SourceAuthenticationError,
)
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.sources import SourceConfigurationInput
from data_platform.layer1.domain.operation import OperationRequest, OperationRun, OperationState
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfiguration,
    SourceHealth,
    SourceLifecycle,
    SslMode,
)
from data_platform.layer1.workers.operation_task import (
    Layer1OperationTaskHandler,
    WorkerRetryRequested,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)


@dataclass(slots=True)
class CapturingPublisher:
    publications: list[OperationPublication] = field(default_factory=list)

    def publish(self, publication: OperationPublication) -> DispatchOutcome:
        self.publications.append(publication)
        return DispatchOutcome(True, 1)


@dataclass(slots=True)
class RuntimeCredentialResolver:
    def resolve(self, credential_ref: str) -> object:
        from data_platform.layer1.application.ports.credentials import (
            ResolvedPostgresqlCredential,
        )

        assert credential_ref == "local://crm-demo"
        return ResolvedPostgresqlCredential("crm_reader", "ephemeral")


@dataclass(slots=True)
class SuccessfulConnector:
    def test_connection(self, *_args: object, **_kwargs: object) -> ConnectionTestObservation:
        return ConnectionTestObservation("crm_dev", "17.6", NOW + timedelta(seconds=1))

    def collect_metadata(self, *_args: object, **_kwargs: object) -> list[object]:
        raise NotImplementedError


@dataclass(slots=True)
class AuthenticationFailureConnector(SuccessfulConnector):
    def test_connection(self, *_args: object, **_kwargs: object) -> ConnectionTestObservation:
        raise SourceAuthenticationError()


@dataclass(slots=True)
class TransientFailureConnector(SuccessfulConnector):
    def test_connection(self, *_args: object, **_kwargs: object) -> ConnectionTestObservation:
        raise DependencyUnavailableError()


@dataclass(slots=True)
class MemoryCatalog:
    source: RegisteredSource
    configurations: dict[int, SourceConfiguration]
    scope: DiscoveryScope
    runs: dict[UUID, OperationRun] = field(default_factory=dict)
    requests: dict[tuple[str, str], OperationRequest] = field(default_factory=dict)
    assets: list[str] = field(default_factory=lambda: ["preserved-snapshot"])

    @contextmanager
    def transaction(self) -> Iterator[MemoryCatalog]:
        yield self

    def lock_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        return self.get_source(tenant_id, source_id)

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        if self.source.tenant_id == tenant_id and self.source.id == source_id:
            return self.source
        return None

    def find_source_by_endpoint(
        self, tenant_id: str, endpoint_fingerprint: str
    ) -> RegisteredSource | None:
        if (
            self.source.tenant_id == tenant_id
            and self.source.logical_endpoint_fingerprint == endpoint_fingerprint
        ):
            return self.source
        return None

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfiguration | None:
        value = self.configurations.get(version)
        if value is not None and value.tenant_id == tenant_id and value.source_id == source_id:
            return value
        return None

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScope | None:
        if (
            self.scope.tenant_id == tenant_id
            and self.scope.source_id == source_id
            and self.scope.version_number == version
        ):
            return self.scope
        return None

    def add_configuration(
        self, source: RegisteredSource, configuration: SourceConfiguration
    ) -> None:
        self.source = source
        self.configurations[configuration.version_number] = configuration

    def get_operation_request(
        self,
        tenant_id: str,
        source_id: UUID,
        operation_type: object,
        idempotency_key: str,
    ) -> OperationRequest | None:
        del source_id
        return self.requests.get((tenant_id, f"{operation_type}:{idempotency_key}"))

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        self.runs[run.id] = run
        self.add_operation_request(request)

    def add_operation_request(self, request: OperationRequest) -> None:
        self.requests[
            (request.tenant_id, f"{request.operation_type}:{request.idempotency_key}")
        ] = request

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None:
        run = self.runs.get(run_id)
        return run if run is not None and run.tenant_id == tenant_id else None

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: object
    ) -> OperationRun | None:
        return next(
            (
                run
                for run in self.runs.values()
                if run.tenant_id == tenant_id
                and run.source_id == source_id
                and run.operation_type == operation_type
                and not run.terminal
            ),
            None,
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
        run = self.runs[run_id]
        assert run.tenant_id == tenant_id
        updated = run.with_dispatch(confirmed=confirmed, attempts=attempts, now=now)
        self.runs[run_id] = updated
        return updated

    def claim_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        source_id: UUID,
        operation_type: object,
        request_fingerprint: str,
        execution_token: UUID,
        now: datetime,
        max_attempts: int,
    ) -> OperationClaim:
        run = self.get_operation(tenant_id, run_id)
        if run is None:
            return OperationClaim("missing", None)
        if (
            run.source_id != source_id
            or run.operation_type != operation_type
            or run.request_fingerprint != request_fingerprint
        ):
            return OperationClaim("conflict", run)
        if run.terminal:
            return OperationClaim("terminal", run)
        if run.state is OperationState.RUNNING:
            return OperationClaim("duplicate", run)
        assert run.execution_attempt_count < max_attempts
        claimed = run.start(execution_token=execution_token, now=now)
        self.runs[run_id] = claimed
        return OperationClaim("claimed", claimed)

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
        return self._complete(
            tenant_id,
            run_id,
            execution_token,
            expected_row_version,
            result,
            None,
            now,
        )

    def requeue_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool:
        run = self.runs[run_id]
        if (
            run.tenant_id != tenant_id
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
            or run.state is not OperationState.RUNNING
        ):
            return False
        self.runs[run_id] = replace(
            run,
            state=OperationState.QUEUED,
            execution_token=None,
            started_at=None,
            updated_at=now,
            row_version=run.row_version + 1,
        )
        return True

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
        del retryable
        return self._complete(
            tenant_id,
            run_id,
            execution_token,
            expected_row_version,
            None,
            (code, message),
            now,
        )

    def _complete(
        self,
        tenant_id: str,
        run_id: UUID,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object] | None,
        failure: tuple[str, str] | None,
        now: datetime,
    ) -> bool:
        run = self.runs[run_id]
        if (
            run.tenant_id != tenant_id
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        terminal = (
            run.succeed(result, now=now)
            if result is not None
            else run.fail(
                code=cast(tuple[str, str], failure)[0],
                message=cast(tuple[str, str], failure)[1],
                retryable=False,
                now=now,
            )
        )
        self.runs[run_id] = terminal
        self.source = self.source.with_connection_result(
            configuration_version=run.configuration_version,
            run_id=run.id,
            succeeded=result is not None,
            now=now,
        )
        return True


def _catalog() -> MemoryCatalog:
    configuration = SourceConfiguration.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        host="crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="CRM Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    scope = DiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )
    return MemoryCatalog(source, {1: configuration}, scope)


def _message(publication: OperationPublication) -> dict[str, object]:
    run = publication.run
    return cast(
        dict[str, object],
        Layer1OperationTaskV1(
            schema_version="1.0",
            producer="data-platform-api",
            operation="connection_test",
            run_id=run.id,
            source_id=run.source_id,
            configuration_version=run.configuration_version,
            scope_version=None,
            environment_id=publication.environment_id,
            tenant_id=run.tenant_id,
            correlation_id=run.correlation_id,
            idempotency_key=publication.idempotency_key,
            request_checksum=run.request_fingerprint,
            published_at=NOW,
            deadline_at=run.deadline_at,
        ).model_dump(mode="python"),
    )


def _execute(
    catalog: MemoryCatalog,
    publisher: CapturingPublisher,
    connector: SuccessfulConnector,
    key: str,
) -> OperationRun:
    repository = cast(CatalogRepository, catalog)
    submitted = StartConnectionTest(repository, publisher, FixedClock(NOW)).execute(
        SOURCE_ID, idempotency_key=key, context=CONTEXT
    )
    handler = Layer1OperationTaskHandler(
        repository,
        cast(CredentialResolver, RuntimeCredentialResolver()),
        cast(PostgresqlConnector, connector),
        FixedClock(NOW + timedelta(seconds=2)),
    )
    outcome = handler.execute(
        _message(publisher.publications[-1]), execution_token=submitted.run.id
    )
    assert outcome.effective_result
    return catalog.runs[submitted.run.id]


def _assert_source_state(
    source: RegisteredSource, lifecycle: SourceLifecycle, health: SourceHealth
) -> None:
    assert source.lifecycle is lifecycle
    assert source.health is health


@pytest.mark.integration
def test_success_activates_source_and_failed_retest_preserves_existing_snapshot() -> None:
    catalog = _catalog()
    publisher = CapturingPublisher()
    success = _execute(catalog, publisher, SuccessfulConnector(), "connection:success")

    assert success.state is OperationState.SUCCEEDED
    _assert_source_state(catalog.source, SourceLifecycle.ACTIVE, SourceHealth.HEALTHY)
    snapshot = tuple(catalog.assets)

    failed = _execute(catalog, publisher, AuthenticationFailureConnector(), "connection:failed")

    assert failed.state is OperationState.FAILED and failed.error_code == "AUTH_ERROR"
    _assert_source_state(catalog.source, SourceLifecycle.ACTIVE, SourceHealth.UNHEALTHY)
    assert tuple(catalog.assets) == snapshot


@pytest.mark.integration
def test_stale_configuration_completion_is_recorded_without_reopening_source_gate() -> None:
    catalog = _catalog()
    publisher = CapturingPublisher()
    repository = cast(CatalogRepository, catalog)
    submitted = StartConnectionTest(repository, publisher, FixedClock(NOW)).execute(
        SOURCE_ID, idempotency_key="connection:stale", context=CONTEXT
    )
    UpdateSourceConfiguration(repository, FixedClock(NOW + timedelta(seconds=1))).execute(
        SOURCE_ID,
        SourceConfigurationInput(
            schema_version="1.0",
            producer="contract-test",
            host="new-crm-db",
            port=5432,
            database_name="crm_dev",
            credential_ref="local://crm-demo",
            ssl_mode="disable",
        ),
        CONTEXT,
    )
    handler = Layer1OperationTaskHandler(
        repository,
        cast(CredentialResolver, RuntimeCredentialResolver()),
        cast(PostgresqlConnector, SuccessfulConnector()),
        FixedClock(NOW + timedelta(seconds=2)),
    )

    outcome = handler.execute(
        _message(publisher.publications[-1]), execution_token=submitted.run.id
    )

    assert outcome.status == "succeeded"
    assert catalog.runs[submitted.run.id].state is OperationState.SUCCEEDED
    assert catalog.source.current_configuration_version == 2
    assert catalog.source.lifecycle is SourceLifecycle.DRAFT
    assert catalog.source.health is SourceHealth.UNKNOWN
    assert catalog.source.latest_connection_run_id is None


@pytest.mark.integration
def test_transient_failure_retries_once_and_terminal_redelivery_is_a_no_op() -> None:
    catalog = _catalog()
    publisher = CapturingPublisher()
    repository = cast(CatalogRepository, catalog)
    submitted = StartConnectionTest(repository, publisher, FixedClock(NOW)).execute(
        SOURCE_ID, idempotency_key="connection:retry", context=CONTEXT
    )
    handler = Layer1OperationTaskHandler(
        repository,
        cast(CredentialResolver, RuntimeCredentialResolver()),
        cast(PostgresqlConnector, TransientFailureConnector()),
        FixedClock(NOW + timedelta(seconds=2)),
    )
    message = _message(publisher.publications[-1])

    with pytest.raises(WorkerRetryRequested):
        handler.execute(message, execution_token=submitted.run.id)
    assert catalog.runs[submitted.run.id].state is OperationState.QUEUED
    assert catalog.runs[submitted.run.id].execution_attempt_count == 1

    failed = handler.execute(message, execution_token=submitted.run.id)
    redelivered = handler.execute(message, execution_token=submitted.run.id)

    assert failed.status == "failed" and failed.attempt == 2
    assert catalog.runs[submitted.run.id].error_code == "DEPENDENCY_UNAVAILABLE"
    assert redelivered.status == "terminal" and not redelivered.effective_result
