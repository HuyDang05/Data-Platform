"""F003/US5 run-state guards, retries, cancel, timeout, and late publication."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.execute_operation import ExecuteCapabilityDiscovery
from data_platform.layer1.contracts.errors import DependencyUnavailableError
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    OpenApiSourceConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("44444444-4444-4444-8444-444444444444")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)


def _queued() -> OperationRun:
    return OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
        run_id=RUN_ID,
    )


def _source() -> RegisteredSource:
    return RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="REST Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
    )


def _configuration() -> object:
    return OpenApiSourceConfiguration(
        profile="3.1.1",
        document_reference_kind="MANAGED_OBJECT",
        document_reference="managed://openapi/v1.yaml",
        service_base_url_override=None,
        credential_ref=None,
        allowed_origins=("https://fixtures.data-platform.local",),
        allow_relative=True,
        max_document_bytes=5_242_880,
        max_total_bytes=26_214_400,
        max_documents=20,
        max_reference_depth=32,
    ).to_protocol(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )


def _scope() -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=1,
        scope_kind=ScopeKind.API_OPERATION,
        rules=(CapabilityScopeRule(effect=ScopeEffect.ALLOW, path_pattern="/**"),),
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )


def _snapshot() -> CompleteDiscoverySnapshot:
    return CompleteDiscoverySnapshot(
        source_type=SourceType.REST_API,
        configuration_version=1,
        scope_version=1,
        candidates=(),
        issues=(),
        present_identity_fingerprints=frozenset(),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=NOW + timedelta(minutes=1),
        profile="3.1.1",
    )


@pytest.mark.integration
def test_claim_from_starting_reaches_running() -> None:
    starting = _queued().begin_starting(now=NOW)
    session = MagicMock()
    session.scalar.return_value = mapping._run_model(starting)
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    claimed = unit.claim_operation(
        CONTEXT.tenant_id,
        starting.id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        request_fingerprint=starting.request_fingerprint,
        execution_token=starting.id,
        now=NOW + timedelta(seconds=1),
        max_attempts=2,
    )
    assert claimed.outcome == "claimed"
    assert claimed.run is not None
    assert claimed.run.state is OperationState.RUNNING
    assert claimed.run.execution_attempt_count == 1


@pytest.mark.integration
def test_timeout_completion_rejects_late_publish() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)
    row = mapping._run_model(running)
    session = MagicMock()
    session.scalar.return_value = row
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    timed = unit.complete_discovery_timeout(
        CONTEXT.tenant_id,
        running.id,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        now=running.deadline_at,
    )
    assert timed is True
    assert row.state == "timed_out"
    published = unit.publish_complete_discovery(
        CONTEXT.tenant_id,
        running.id,
        execution_token=RUN_ID,
        expected_row_version=running.row_version + 1,
        snapshot=_snapshot(),
        now=running.deadline_at,
    )
    assert published is None


@pytest.mark.integration
def test_cancel_request_then_late_publish_is_rejected() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)
    session = MagicMock()
    session.scalar.return_value = mapping._run_model(running)
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    requested = unit.request_cancel_operation(
        CONTEXT.tenant_id, running.id, now=NOW + timedelta(seconds=1)
    )
    assert requested is not None
    assert requested.state is OperationState.CANCEL_REQUESTED

    session.scalar.return_value = mapping._run_model(requested)
    published = unit.publish_complete_discovery(
        CONTEXT.tenant_id,
        running.id,
        execution_token=RUN_ID,
        expected_row_version=requested.row_version,
        snapshot=_snapshot(),
        now=NOW + timedelta(minutes=1),
    )
    failed = unit.complete_discovery_failure(
        CONTEXT.tenant_id,
        running.id,
        execution_token=RUN_ID,
        expected_row_version=requested.row_version,
        code="INTERNAL_ERROR",
        message="late",
        retryable=False,
        now=NOW + timedelta(minutes=1),
    )
    assert published is None
    assert failed is False


@pytest.mark.integration
def test_partial_success_does_not_mutate_assets() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)
    session = MagicMock()
    session.scalar.return_value = mapping._run_model(running)
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    terminal = unit.complete_discovery_partial(
        CONTEXT.tenant_id,
        running.id,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        result={"result_type": "REST_DISCOVERY", "complete": False, "asset_count": 0},
        now=NOW + timedelta(minutes=1),
    )
    assert terminal is not None
    assert terminal.state is OperationState.PARTIAL_SUCCESS
    session.add_all.assert_not_called()


@pytest.mark.integration
def test_transient_error_requeues_permanent_error_fails() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)
    unit = MagicMock()
    unit.get_source.return_value = _source()
    unit.get_configuration.return_value = _configuration()
    unit.get_scope.return_value = _scope()
    unit.requeue_operation.return_value = True
    unit.complete_discovery_failure.return_value = True
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    connector = MagicMock()
    connector.collect_metadata.side_effect = DependencyUnavailableError("upstream 503")
    credentials = MagicMock()
    credentials.resolve.return_value = MagicMock()
    executor = ExecuteCapabilityDiscovery(
        cast(CatalogRepository, repository),
        credentials,
        connector,
        FixedClock(NOW + timedelta(seconds=1)),
    )
    retry = executor.execute(running, execution_token=RUN_ID)
    assert retry.status == "retry"
    unit.requeue_operation.assert_called_once()

    exhausted = replace(running, execution_attempt_count=2)
    failed = executor.execute(exhausted, execution_token=RUN_ID)
    assert failed.status == "failed"
    unit.complete_discovery_failure.assert_called_once()


@pytest.mark.integration
def test_cancel_use_case_is_idempotent_for_terminal_runs() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)
    cancelled = running.request_cancel(now=NOW).cancel(now=NOW)
    unit = MagicMock()
    unit.get_operation.return_value = cancelled
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    outcome = CancelOperation(cast(CatalogRepository, repository), FixedClock(NOW)).execute(
        RUN_ID, CONTEXT
    )
    assert not outcome.requested
    assert outcome.run.state is OperationState.CANCELLED
    unit.request_cancel_operation.assert_not_called()
