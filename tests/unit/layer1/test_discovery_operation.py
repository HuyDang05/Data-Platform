"""US4 discovery eligibility, idempotency, and state tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.application.use_cases.start_operation import StartDiscovery
from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.domain.operation import (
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
CONNECTION_ID = UUID("22222222-2222-4222-8222-222222222222")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)


def _eligible() -> tuple[RegisteredSource, DiscoveryScope, OperationRun]:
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
    ).with_connection_result(
        configuration_version=1,
        run_id=CONNECTION_ID,
        succeeded=True,
        now=NOW,
    )
    scope = DiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )
    connection = (
        OperationRun.queued(
            tenant_id=CONTEXT.tenant_id,
            source_id=SOURCE_ID,
            operation_type=OperationType.CONNECTION_TEST,
            configuration_version=1,
            scope_version=None,
            correlation_id=CONTEXT.correlation_id,
            created_at=NOW - timedelta(seconds=3),
            deadline_at=NOW + timedelta(seconds=27),
            run_id=CONNECTION_ID,
        )
        .start(execution_token=CONNECTION_ID, now=NOW - timedelta(seconds=2))
        .succeed(
            {
                "connected": True,
                "database_name": "crm_dev",
                "server_version": "17.6",
                "tested_at": NOW.isoformat(),
            },
            now=NOW - timedelta(seconds=1),
        )
    )
    return source, scope, connection


def _start_unit() -> tuple[MagicMock, MagicMock, MagicMock, StartDiscovery]:
    source, scope, connection = _eligible()
    unit = MagicMock()
    unit.lock_source.return_value = source
    unit.get_scope.return_value = scope
    unit.get_operation.side_effect = lambda _tenant, run_id: (
        connection if run_id == CONNECTION_ID else None
    )
    unit.get_operation_request.return_value = None
    unit.find_active_operation.return_value = None
    unit.record_dispatch.side_effect = lambda _tenant, _run_id, **kwargs: (
        unit.add_operation.call_args.args[1].with_dispatch(
            confirmed=kwargs["confirmed"], attempts=kwargs["attempts"], now=kwargs["now"]
        )
    )
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    publisher = MagicMock()
    publisher.publish.return_value = DispatchOutcome(True, 1)
    start = StartDiscovery(
        cast(CatalogRepository, repository), publisher, FixedClock(NOW), deadline_seconds=120
    )
    return unit, repository, publisher, start


@pytest.mark.unit
def test_discovery_requires_healthy_current_successful_connection() -> None:
    unit, _, publisher, start = _start_unit()
    source, _, connection = _eligible()

    for ineligible in (
        replace(source, lifecycle=SourceLifecycle.DRAFT),
        replace(source, health=SourceHealth.UNHEALTHY),
        replace(source, latest_connection_run_id=None),
    ):
        unit.lock_source.return_value = ineligible
        with pytest.raises(ConflictError):
            start.execute(SOURCE_ID, idempotency_key="discovery:gate", context=CONTEXT)

    unit.lock_source.return_value = source
    unit.get_operation.side_effect = lambda *_: replace(connection, configuration_version=2)
    with pytest.raises(ConflictError):
        start.execute(SOURCE_ID, idempotency_key="discovery:stale", context=CONTEXT)
    publisher.publish.assert_not_called()


@pytest.mark.unit
def test_discovery_submission_pins_versions_and_dispatches_after_durable_run() -> None:
    unit, _, publisher, start = _start_unit()

    result = start.execute(SOURCE_ID, idempotency_key="discovery:0001", context=CONTEXT)

    request, run = unit.add_operation.call_args.args
    assert result.created and result.run.dispatch_state.value == "published"
    assert run.operation_type is OperationType.DISCOVERY
    assert (run.configuration_version, run.scope_version) == (1, 1)
    assert run.deadline_at == NOW + timedelta(seconds=120)
    assert request.request_fingerprint == run.request_fingerprint
    publication = publisher.publish.call_args.args[0]
    assert publication.run == run and publication.idempotency_key == "discovery:0001"


@pytest.mark.unit
def test_same_key_reuses_run_but_changed_fingerprint_conflicts() -> None:
    unit, _, publisher, start = _start_unit()
    _, _, connection = _eligible()
    run = OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
    )
    request = OperationRequest(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        idempotency_key="discovery:0001",
        request_fingerprint=run.request_fingerprint,
        run_id=run.id,
        created_at=NOW,
    )
    unit.get_operation.side_effect = lambda _tenant, run_id: (
        connection if run_id == CONNECTION_ID else run
    )
    unit.get_operation_request.return_value = request

    same = start.execute(SOURCE_ID, idempotency_key=request.idempotency_key, context=CONTEXT)
    assert not same.created and same.run == run
    publisher.publish.assert_not_called()

    unit.lock_source.return_value = replace(
        cast(RegisteredSource, unit.lock_source.return_value),
        health=SourceHealth.UNHEALTHY,
    )
    retry_after_health_change = start.execute(
        SOURCE_ID, idempotency_key=request.idempotency_key, context=CONTEXT
    )
    assert retry_after_health_change.run == run

    unit.get_operation_request.return_value = replace(request, request_fingerprint="f" * 64)
    with pytest.raises(ConflictError):
        start.execute(SOURCE_ID, idempotency_key=request.idempotency_key, context=CONTEXT)


@pytest.mark.unit
def test_different_key_aliases_the_single_active_discovery() -> None:
    unit, _, publisher, start = _start_unit()
    active = OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
    )
    unit.find_active_operation.return_value = active

    result = start.execute(SOURCE_ID, idempotency_key="discovery:other", context=CONTEXT)

    assert result.run == active and not result.created
    assert unit.add_operation_request.call_args.args[0].run_id == active.id
    publisher.publish.assert_not_called()


@pytest.mark.unit
def test_discovery_transitions_are_linear_and_terminal_is_immutable() -> None:
    run = OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
    )
    with pytest.raises(ValueError):
        run.succeed({"asset_count": 0}, now=NOW)
    terminal = run.start(execution_token=run.id, now=NOW).fail(
        code="METADATA_COLLECTION_ERROR",
        message="Collection failed",
        retryable=False,
        now=NOW + timedelta(seconds=1),
    )
    assert terminal.state is OperationState.FAILED
    with pytest.raises(ValueError):
        terminal.fail(code="INTERNAL_ERROR", message="again", retryable=False, now=NOW)
