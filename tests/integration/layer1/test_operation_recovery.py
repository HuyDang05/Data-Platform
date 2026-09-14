"""US4 bounded operation recovery and permanent failure tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.catalog import CatalogRepository, OperationClaim
from data_platform.layer1.application.ports.connector import PostgresqlConnector
from data_platform.layer1.application.ports.credentials import CredentialResolver
from data_platform.layer1.contracts.errors import SourceAuthenticationError
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")


def _discovery() -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )


def _claim(unit: SqlCatalogUnitOfWork, run: OperationRun, now: datetime) -> OperationClaim:
    return unit.claim_operation(
        run.tenant_id,
        run.id,
        source_id=run.source_id,
        operation_type=run.operation_type,
        request_fingerprint=run.request_fingerprint,
        execution_token=run.id,
        now=now,
        max_attempts=2,
    )


@pytest.mark.integration
def test_worker_crash_reclaims_stale_claim_then_exhausts_retry_budget() -> None:
    running = _discovery().start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    row = mapping._run_model(running)
    session = MagicMock()
    session.scalar.return_value = row
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    reclaimed = _claim(unit, running, NOW + timedelta(seconds=32))
    exhausted = _claim(unit, cast(OperationRun, reclaimed.run), NOW + timedelta(seconds=63))

    assert reclaimed.outcome == "claimed" and reclaimed.run is not None
    assert reclaimed.run.execution_attempt_count == 2
    assert exhausted.outcome == "exhausted" and exhausted.run is not None
    assert exhausted.run.state is OperationState.FAILED


@pytest.mark.integration
def test_deadline_fails_queued_run_without_execution() -> None:
    queued = _discovery()
    row = mapping._run_model(queued)
    session = MagicMock()
    session.scalar.return_value = row
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    expired = _claim(unit, queued, queued.deadline_at)

    assert expired.outcome == "expired" and expired.run is not None
    assert expired.run.state is OperationState.FAILED
    assert expired.run.execution_attempt_count == 0


@pytest.mark.integration
def test_permanent_worker_error_does_not_requeue() -> None:
    queued = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    )
    running = queued.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    unit = MagicMock()
    unit.claim_operation.return_value = OperationClaim("claimed", running)
    unit.get_source.return_value = MagicMock(current_scope_version=1)
    unit.get_configuration.return_value = MagicMock(credential_ref="local://crm-demo")
    unit.get_scope.return_value = object()
    unit.complete_connection_failure.return_value = True
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    resolver = MagicMock()
    resolver.resolve.return_value = object()
    connector = MagicMock()
    connector.test_connection.side_effect = SourceAuthenticationError()
    handler = Layer1OperationTaskHandler(
        cast(CatalogRepository, repository),
        cast(CredentialResolver, resolver),
        cast(PostgresqlConnector, connector),
        FixedClock(NOW + timedelta(seconds=2)),
    )
    message = {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "connection_test",
        "run_id": str(RUN_ID),
        "source_id": str(SOURCE_ID),
        "configuration_version": 1,
        "scope_version": None,
        "environment_id": "f001-test",
        "tenant_id": "synthetic-tenant",
        "correlation_id": str(CORRELATION_ID),
        "idempotency_key": "connection:permanent",
        "request_checksum": queued.request_fingerprint,
        "published_at": NOW.isoformat(),
        "deadline_at": queued.deadline_at.isoformat(),
    }

    outcome = handler.execute(message, execution_token=RUN_ID)

    assert outcome.status == "failed" and outcome.effective_result
    unit.requeue_operation.assert_not_called()
    assert unit.complete_connection_failure.call_args.kwargs["code"] == "AUTH_ERROR"


@pytest.mark.integration
def test_invalid_and_terminal_transitions_are_rejected() -> None:
    queued = _discovery()
    with pytest.raises(ValueError):
        queued.succeed({"asset_count": 0}, now=NOW)
    terminal = queued.fail(
        code="METADATA_COLLECTION_ERROR",
        message="Collection failed",
        retryable=False,
        now=NOW + timedelta(seconds=1),
    )
    with pytest.raises(ValueError):
        terminal.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=2))
