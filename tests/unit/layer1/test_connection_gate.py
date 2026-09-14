"""US2 connection gate, configuration version, and submission tests."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.application.use_cases.start_operation import StartConnectionTest
from data_platform.layer1.application.use_cases.update_source import UpdateSourceConfiguration
from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.contracts.sources import SourceConfigurationInput
from data_platform.layer1.domain.operation import (
    DispatchState,
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
)
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfiguration,
    SourceHealth,
    SourceLifecycle,
    SslMode,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)


def _configuration(version: int = 1, *, host: str = "crm-db") -> SourceConfiguration:
    return SourceConfiguration.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=version,
        host=host,
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )


def _source() -> RegisteredSource:
    configuration = _configuration()
    return RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="CRM Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
    )


def _scope() -> DiscoveryScope:
    return DiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )


@contextmanager
def _transaction(unit: MagicMock, events: list[str], label: str) -> Iterator[MagicMock]:
    events.append(f"{label}:begin")
    try:
        yield unit
    finally:
        events.append(f"{label}:commit")


@pytest.mark.unit
def test_configuration_update_is_immutable_and_resets_current_connection_gate() -> None:
    source = _source().with_connection_result(
        configuration_version=1,
        run_id=RUN_ID,
        succeeded=True,
        now=NOW,
    )
    unit = MagicMock()
    unit.lock_source.return_value = source
    unit.get_scope.return_value = _scope()
    unit.find_source_by_endpoint.return_value = None
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    update = UpdateSourceConfiguration(
        cast(CatalogRepository, repository), FixedClock(NOW + timedelta(seconds=1))
    )
    request = SourceConfigurationInput(
        schema_version="1.0",
        producer="contract-test",
        host="new-crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode="require",
    )

    result = update.execute(SOURCE_ID, request, CONTEXT)

    assert result.configuration.version_number == 2
    assert result.configuration.host == "new-crm-db"
    assert result.source.current_configuration_version == 2
    assert result.source.lifecycle is SourceLifecycle.DRAFT
    assert result.source.health is SourceHealth.UNKNOWN
    assert source.current_configuration_version == 1
    unit.add_configuration.assert_called_once_with(result.source, result.configuration)


@pytest.mark.unit
def test_connection_submission_commits_run_before_reference_only_publish() -> None:
    events: list[str] = []
    source = _source()
    create_unit = MagicMock()
    create_unit.lock_source.return_value = source
    create_unit.get_operation_request.return_value = None
    create_unit.find_active_operation.return_value = None
    dispatch_unit = MagicMock()
    repository = MagicMock()
    repository.transaction.side_effect = [
        _transaction(create_unit, events, "create"),
        _transaction(dispatch_unit, events, "dispatch"),
    ]
    publisher = MagicMock()

    def publish(*_: object, **__: object) -> DispatchOutcome:
        events.append("publish")
        return DispatchOutcome(confirmed=True, attempts=1)

    publisher.publish.side_effect = publish
    dispatch_unit.record_dispatch.side_effect = lambda *_args, **_kwargs: cast(
        OperationRun,
        create_unit.add_operation.call_args.args[1],
    ).with_dispatch(confirmed=True, attempts=1, now=NOW)
    start = StartConnectionTest(
        cast(CatalogRepository, repository),
        publisher,
        FixedClock(NOW),
        deadline_seconds=30,
    )

    result = start.execute(SOURCE_ID, idempotency_key="connection:0001", context=CONTEXT)

    request, run = create_unit.add_operation.call_args.args
    assert isinstance(request, OperationRequest)
    assert run.operation_type is OperationType.CONNECTION_TEST
    assert run.configuration_version == 1 and run.scope_version is None
    assert run.deadline_at == NOW + timedelta(seconds=30)
    assert result.created is True
    assert result.run.dispatch_state is DispatchState.PUBLISHED
    assert events == [
        "create:begin",
        "create:commit",
        "publish",
        "dispatch:begin",
        "dispatch:commit",
    ]


@pytest.mark.unit
def test_same_connection_idempotency_key_returns_existing_run_without_publish() -> None:
    run = OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    )
    request = OperationRequest(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        idempotency_key="connection:0001",
        request_fingerprint=run.request_fingerprint,
        run_id=run.id,
        created_at=NOW,
    )
    unit = MagicMock()
    unit.lock_source.return_value = _source()
    unit.get_operation_request.return_value = request
    unit.get_operation.return_value = run
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    publisher = MagicMock()
    start = StartConnectionTest(
        cast(CatalogRepository, repository), publisher, FixedClock(NOW), deadline_seconds=30
    )

    result = start.execute(SOURCE_ID, idempotency_key=request.idempotency_key, context=CONTEXT)

    assert result.run == run and result.created is False
    publisher.publish.assert_not_called()

    unit.get_operation_request.return_value = OperationRequest(
        tenant_id=request.tenant_id,
        source_id=request.source_id,
        operation_type=request.operation_type,
        idempotency_key=request.idempotency_key,
        request_fingerprint="f" * 64,
        run_id=request.run_id,
        created_at=request.created_at,
    )
    with pytest.raises(ConflictError):
        start.execute(SOURCE_ID, idempotency_key=request.idempotency_key, context=CONTEXT)


@pytest.mark.unit
def test_connection_completion_updates_only_current_configuration_source_gate() -> None:
    source = _source()
    succeeded = source.with_connection_result(
        configuration_version=1,
        run_id=RUN_ID,
        succeeded=True,
        now=NOW,
    )
    changed = succeeded.with_configuration(_configuration(2, host="new-db"), now=NOW)
    stale = changed.with_connection_result(
        configuration_version=1,
        run_id=UUID(int=9),
        succeeded=False,
        now=NOW + timedelta(seconds=1),
    )
    current_failure = succeeded.with_connection_result(
        configuration_version=1,
        run_id=UUID(int=8),
        succeeded=False,
        now=NOW + timedelta(seconds=1),
    )

    assert succeeded.lifecycle is SourceLifecycle.ACTIVE
    assert succeeded.health is SourceHealth.HEALTHY
    assert stale is changed
    assert current_failure.lifecycle is SourceLifecycle.ACTIVE
    assert current_failure.health is SourceHealth.UNHEALTHY


@pytest.mark.unit
def test_operation_run_connection_transitions_are_legal_and_terminal() -> None:
    run = OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
    )
    running = run.start(execution_token=run.id, now=NOW + timedelta(seconds=1))
    succeeded = running.succeed(
        {"connected": True, "database_name": "crm_dev", "tested_at": NOW.isoformat()},
        now=NOW + timedelta(seconds=2),
    )

    assert [run.state, running.state, succeeded.state] == [
        OperationState.QUEUED,
        OperationState.RUNNING,
        OperationState.SUCCEEDED,
    ]
    assert succeeded.terminal
    with pytest.raises(ValueError, match="only a running"):
        succeeded.succeed({}, now=NOW)
