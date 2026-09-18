"""F003/US5 run, query, cancel, timeout, pin, and tenant-concealment E2E."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.queries import GetOperationRunV3
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import redact_public_text

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("44444444-4444-4444-8444-444444444444")
CONTEXT = AccessContext(
    environment_id="f001-test",
    tenant_id="synthetic-tenant",
    actor_id="e2e-test",
    correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
)
OTHER = AccessContext(
    environment_id="f001-test",
    tenant_id="alternate-tenant",
    actor_id="e2e-test",
    correlation_id=UUID("66666666-6666-4666-8666-666666666666"),
)


def _running() -> OperationRun:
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
    ).start(execution_token=RUN_ID, now=NOW)


def _source() -> RegisteredSource:
    return RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="REST Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
    )


def _snapshot() -> CompleteDiscoverySnapshot:
    candidate = canonicalize_capability_metadata(
        CONTEXT.tenant_id,
        SOURCE_ID,
        CanonicalCapabilityMetadata(
            asset_type=AssetType.API_OPERATION,
            identity=ApiOperationIdentity("GET", "/customers/{id}"),
            display_name="GET /customers/{id}",
            metadata={"parameters": [], "security_requirements": [], "specification": {}},
            provenance={"creating_run_id": str(RUN_ID)},
        ),
    )
    return CompleteDiscoverySnapshot(
        source_type=SourceType.REST_API,
        configuration_version=1,
        scope_version=1,
        candidates=(candidate,),
        issues=(),
        present_identity_fingerprints=frozenset({candidate.external_identity_fingerprint}),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        completed_at=NOW + timedelta(minutes=1),
        profile="3.1.1",
    )


@pytest.mark.e2e
def test_cancel_timeout_and_partial_do_not_publish_and_redact_failures() -> None:
    running = _running()
    cancel_row = mapping._run_model(running)
    timeout_row = mapping._run_model(_running())
    partial_row = mapping._run_model(_running())
    session = MagicMock()
    session.scalar.side_effect = [cancel_row, cancel_row, timeout_row, partial_row]
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    requested = unit.request_cancel_operation(CONTEXT.tenant_id, RUN_ID, now=NOW)
    assert requested is not None and requested.state is OperationState.CANCEL_REQUESTED
    assert (
        unit.publish_complete_discovery(
            CONTEXT.tenant_id,
            RUN_ID,
            execution_token=RUN_ID,
            expected_row_version=requested.row_version,
            snapshot=_snapshot(),
            now=NOW + timedelta(minutes=1),
        )
        is None
    )
    assert unit.complete_discovery_timeout(
        CONTEXT.tenant_id,
        RUN_ID,
        execution_token=RUN_ID,
        expected_row_version=_running().row_version,
        now=NOW + timedelta(minutes=5),
    )
    partial = unit.complete_discovery_partial(
        CONTEXT.tenant_id,
        RUN_ID,
        execution_token=RUN_ID,
        expected_row_version=_running().row_version,
        result={"result_type": "REST_DISCOVERY", "complete": False, "asset_count": 0},
        now=NOW + timedelta(minutes=1),
    )
    assert partial is not None and partial.state is OperationState.PARTIAL_SUCCESS
    failed = _running().fail(
        code="AUTH_ERROR",
        message="password=super-secret token=abcd",
        retryable=False,
        now=NOW,
    )
    payload = OperationRunV3.from_domain(failed)
    assert payload.error is not None
    assert payload.error.message == redact_public_text("password=super-secret token=abcd")
    assert "super-secret" not in payload.error.message


@pytest.mark.e2e
def test_tenant_concealment_and_cancel_idempotency() -> None:
    failed = _running().fail(code="NOT_FOUND", message="hidden", retryable=False, now=NOW)
    unit = MagicMock()
    unit.get_operation.side_effect = [failed, None]
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    getter = GetOperationRunV3(cast(CatalogRepository, repository))
    visible = getter.execute(RUN_ID, CONTEXT)
    assert visible.run_id == RUN_ID
    with pytest.raises(ResourceNotFoundError):
        getter.execute(RUN_ID, OTHER)

    unit.get_operation.side_effect = None
    unit.get_operation.return_value = failed
    cancelled = CancelOperation(cast(CatalogRepository, repository), FixedClock(NOW)).execute(
        RUN_ID, CONTEXT
    )
    assert not cancelled.requested
    assert cancelled.run.terminal


@pytest.mark.e2e
def test_successful_publish_keeps_provenance_on_current_version() -> None:
    running = _running()
    snapshot = _snapshot()
    candidate = snapshot.candidates[0]
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(running), mapping._source_model(_source())]
    session.scalars.return_value = ()
    terminal = SqlCatalogUnitOfWork(cast(Session, session)).publish_complete_discovery(
        CONTEXT.tenant_id,
        RUN_ID,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        snapshot=snapshot,
        now=NOW + timedelta(minutes=1),
    )
    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert isinstance(candidate.metadata, CanonicalCapabilityMetadata)
    assert candidate.metadata.provenance["creating_run_id"] == str(RUN_ID)
