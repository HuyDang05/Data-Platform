"""Phase 9 idempotency, concurrency, and PDF worker delivery integration tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.catalog import CatalogRepository, OperationClaim
from data_platform.layer1.application.ports.connector import (
    CompleteDiscoverySnapshot,
    FileCollectionConnector,
    PostgresqlConnector,
)
from data_platform.layer1.application.ports.credentials import (
    CredentialResolver,
    ObjectStoreCredentialResolver,
)
from data_platform.layer1.application.use_cases.execute_operation import (
    DiscoveryExecutionOutcome,
    ExecuteFileDiscovery,
)
from data_platform.layer1.application.use_cases.start_operation import StartDiscovery
from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_discovery_submission import (
    CONTEXT,
    NOW,
    SOURCE_ID,
    _catalog,
    _message,
    _Publisher,
)


@pytest.mark.integration
def test_concurrent_equivalent_keys_share_one_run_and_one_dispatch() -> None:
    catalog = _catalog()
    publisher = _Publisher()
    start = StartDiscovery(cast(CatalogRepository, catalog), publisher, FixedClock(NOW))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = tuple(
            pool.map(
                lambda key: start.execute(SOURCE_ID, idempotency_key=key, context=CONTEXT),
                ("pdf-race-key-a", "pdf-race-key-b"),
            )
        )

    assert len({result.run.id for result in results}) == 1
    assert sum(result.created for result in results) == 1
    assert len(catalog.runs) == 2  # one connection gate plus one discovery
    assert len(publisher.publications) == 1


@pytest.mark.integration
def test_active_run_with_different_pinned_input_conflicts_without_alias_or_dispatch() -> None:
    catalog = _catalog()
    publisher = _Publisher()
    start = StartDiscovery(cast(CatalogRepository, catalog), publisher, FixedClock(NOW))
    active = start.execute(SOURCE_ID, idempotency_key="pdf-active-v1", context=CONTEXT)
    catalog.scopes[2] = DiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=2,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "reports*", (ObjectType.TABLE,)),),
        created_by=CONTEXT.actor_id,
        created_at=NOW + timedelta(seconds=1),
    )
    catalog.source = replace(catalog.source, current_scope_version=2, row_version=2)

    with pytest.raises(ConflictError) as raised:
        start.execute(SOURCE_ID, idempotency_key="pdf-active-v2", context=CONTEXT)

    assert raised.value.details == {
        "field": "idempotency_key",
        "run_id": str(active.run.id),
    }
    assert len(catalog.requests) == 1
    assert len(publisher.publications) == 1


def _running_pdf_run() -> OperationRun:
    run_id = UUID("44444444-4444-4444-8444-444444444444")
    return OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=2),
        run_id=run_id,
    ).start(execution_token=run_id, now=NOW + timedelta(seconds=1))


def _pdf_source() -> RegisteredSource:
    return RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="PDF Demo",
        endpoint_fingerprint="f" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )


def _handler(unit: MagicMock, executor: MagicMock) -> Layer1OperationTaskHandler:
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    return Layer1OperationTaskHandler(
        cast(CatalogRepository, repository),
        cast(CredentialResolver, object()),
        cast(PostgresqlConnector, object()),
        FixedClock(NOW + timedelta(seconds=2)),
        discovery_executors={SourceType.PDF_COLLECTION: executor},
    )


@pytest.mark.integration
def test_duplicate_and_out_of_order_pdf_deliveries_do_not_execute_or_publish_again() -> None:
    running = _running_pdf_run()
    terminal = running.succeed({"result_type": "PDF_DISCOVERY"}, now=NOW + timedelta(seconds=3))
    executor = MagicMock()
    executor.execute.return_value = DiscoveryExecutionOutcome("succeeded", terminal, True)
    unit = MagicMock()
    unit.claim_operation.side_effect = (
        OperationClaim("claimed", running),
        OperationClaim("terminal", terminal),
        OperationClaim("conflict", terminal),
    )
    unit.get_source.return_value = _pdf_source()
    handler = _handler(unit, executor)
    publication = MagicMock()
    publication.run = running
    publication.environment_id = CONTEXT.environment_id
    publication.idempotency_key = "pdf-worker-delivery"
    message = _message(publication)

    first = handler.execute(message, execution_token=running.id)
    duplicate = handler.execute(message, execution_token=running.id)
    stale = handler.execute(
        {**message, "request_checksum": "e" * 64}, execution_token=running.id
    )

    assert first.status == "succeeded" and first.effective_result
    assert duplicate.status == "terminal" and not duplicate.effective_result
    assert stale.status == "conflict" and not stale.effective_result
    executor.execute.assert_called_once_with(running, execution_token=running.id)


@pytest.mark.integration
def test_pdf_source_lookup_failure_uses_discovery_terminal_cas() -> None:
    running = _running_pdf_run()
    unit = MagicMock()
    unit.claim_operation.return_value = OperationClaim("claimed", running)
    unit.get_source.return_value = None
    unit.complete_discovery_failure.return_value = True
    executor = MagicMock()
    handler = _handler(unit, executor)
    publication = MagicMock(
        run=running,
        environment_id=CONTEXT.environment_id,
        idempotency_key="pdf-source-missing",
    )

    outcome = handler.execute(_message(publication), execution_token=running.id)

    assert outcome.status == "failed" and outcome.effective_result
    unit.complete_discovery_failure.assert_called_once()
    unit.complete_connection_failure.assert_not_called()
    executor.execute.assert_not_called()


@pytest.mark.integration
def test_file_executor_rejects_terminal_or_wrong_token_before_external_io() -> None:
    running = _running_pdf_run()
    terminal = running.succeed({"result_type": "PDF_DISCOVERY"}, now=NOW + timedelta(seconds=3))
    repository = MagicMock()
    resolver = MagicMock()
    connector = MagicMock()
    executor = ExecuteFileDiscovery(
        cast(CatalogRepository, repository),
        cast(ObjectStoreCredentialResolver, resolver),
        cast(FileCollectionConnector, connector),
        FixedClock(NOW + timedelta(seconds=4)),
    )

    terminal_outcome = executor.execute(terminal, execution_token=running.id)
    stale_outcome = executor.execute(
        running,
        execution_token=UUID("55555555-5555-4555-8555-555555555555"),
    )

    assert terminal_outcome.status == stale_outcome.status == "duplicate"
    assert not terminal_outcome.effective_result and not stale_outcome.effective_result
    repository.transaction.assert_not_called()
    resolver.resolve.assert_not_called()
    connector.collect_metadata.assert_not_called()


@pytest.mark.integration
def test_terminal_and_stale_publication_attempts_cannot_mutate_pdf_catalog() -> None:
    running = _running_pdf_run()
    terminal = running.succeed({"result_type": "PDF_DISCOVERY"}, now=NOW + timedelta(seconds=3))
    snapshot = cast(CompleteDiscoverySnapshot, MagicMock())

    for persisted, token, row_version in (
        (terminal, running.id, terminal.row_version),
        (
            running,
            UUID("55555555-5555-4555-8555-555555555555"),
            running.row_version,
        ),
        (running, running.id, running.row_version - 1),
    ):
        session = MagicMock()
        session.scalar.return_value = mapping._run_model(persisted)
        published = SqlCatalogUnitOfWork(cast(Session, session)).publish_file_discovery(
            CONTEXT.tenant_id,
            running.id,
            execution_token=token,
            expected_row_version=row_version,
            snapshot=snapshot,
            now=NOW + timedelta(seconds=4),
        )

        assert published is None
        session.scalars.assert_not_called()
        session.add.assert_not_called()
        session.add_all.assert_not_called()
