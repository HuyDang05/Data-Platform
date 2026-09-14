"""US4 discovery submission, race, pinning, and delivery acceptance tests."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from threading import RLock
from typing import cast
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository, OperationClaim
from data_platform.layer1.application.ports.connector import PostgresqlConnector
from data_platform.layer1.application.ports.credentials import CredentialResolver
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
)
from data_platform.layer1.application.use_cases.start_operation import StartDiscovery
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.domain.operation import (
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
)
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration, SslMode
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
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


@dataclass(slots=True)
class _Publisher:
    publications: list[OperationPublication] = field(default_factory=list)
    lock: RLock = field(default_factory=RLock)

    def publish(self, publication: OperationPublication) -> DispatchOutcome:
        with self.lock:
            self.publications.append(publication)
        return DispatchOutcome(True, 1)


@dataclass(slots=True)
class _Catalog:
    source: RegisteredSource
    scopes: dict[int, DiscoveryScope]
    runs: dict[UUID, OperationRun]
    requests: dict[tuple[OperationType, str], OperationRequest] = field(default_factory=dict)
    lock: RLock = field(default_factory=RLock)

    @contextmanager
    def transaction(self) -> Iterator[_Catalog]:
        with self.lock:
            yield self

    def lock_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        return self.get_source(tenant_id, source_id)

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        if (tenant_id, source_id) == (self.source.tenant_id, self.source.id):
            return self.source
        return None

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScope | None:
        scope = self.scopes.get(version)
        if scope is None or (scope.tenant_id, scope.source_id) != (tenant_id, source_id):
            return None
        return scope

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None:
        run = self.runs.get(run_id)
        return run if run is not None and run.tenant_id == tenant_id else None

    def get_operation_request(
        self,
        tenant_id: str,
        source_id: UUID,
        operation_type: OperationType,
        idempotency_key: str,
    ) -> OperationRequest | None:
        if (tenant_id, source_id) != (self.source.tenant_id, self.source.id):
            return None
        return self.requests.get((operation_type, idempotency_key))

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None:
        return next(
            (
                run
                for run in self.runs.values()
                if run.tenant_id == tenant_id
                and run.source_id == source_id
                and run.operation_type is operation_type
                and not run.terminal
            ),
            None,
        )

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        self.runs[run.id] = run
        self.add_operation_request(request)

    def add_operation_request(self, request: OperationRequest) -> None:
        self.requests[(request.operation_type, request.idempotency_key)] = request

    def record_dispatch(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        confirmed: bool,
        attempts: int,
        now: datetime,
    ) -> OperationRun:
        run = cast(OperationRun, self.get_operation(tenant_id, run_id))
        updated = run.with_dispatch(confirmed=confirmed, attempts=attempts, now=now)
        self.runs[run_id] = updated
        return updated

    def claim_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        source_id: UUID,
        operation_type: OperationType,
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
            or run.operation_type is not operation_type
            or run.request_fingerprint != request_fingerprint
        ):
            return OperationClaim("conflict", run)
        if run.terminal:
            return OperationClaim("terminal", run)
        if run.state is OperationState.RUNNING:
            return OperationClaim("duplicate", run)
        assert run.execution_attempt_count < max_attempts
        claimed = run.start(execution_token=execution_token, now=now)
        self.runs[run.id] = claimed
        return OperationClaim("claimed", claimed)


def _catalog() -> _Catalog:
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
    return _Catalog(source, {1: scope}, {connection.id: connection})


def _message(publication: OperationPublication) -> dict[str, object]:
    run = publication.run
    return cast(
        dict[str, object],
        Layer1OperationTaskV1(
            schema_version="1.0",
            producer="data-platform-api",
            operation="discovery",
            run_id=run.id,
            source_id=run.source_id,
            configuration_version=run.configuration_version,
            scope_version=run.scope_version,
            environment_id=publication.environment_id,
            tenant_id=run.tenant_id,
            correlation_id=run.correlation_id,
            idempotency_key=publication.idempotency_key,
            request_checksum=run.request_fingerprint,
            published_at=NOW,
            deadline_at=run.deadline_at,
        ).model_dump(mode="python"),
    )


@pytest.mark.integration
def test_concurrent_different_keys_alias_one_async_pinned_discovery() -> None:
    catalog = _catalog()
    publisher = _Publisher()
    start = StartDiscovery(cast(CatalogRepository, catalog), publisher, FixedClock(NOW))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda key: start.execute(SOURCE_ID, idempotency_key=key, context=CONTEXT),
                ("discovery:race-a", "discovery:race-b"),
            )
        )

    assert len({result.run.id for result in results}) == 1
    assert sum(result.created for result in results) == 1
    run = results[0].run
    assert run.state is OperationState.QUEUED
    assert (run.configuration_version, run.scope_version) == (1, 1)
    assert len(catalog.requests) == 2 and len(publisher.publications) == 1


@pytest.mark.integration
def test_duplicate_key_reuses_the_original_run_without_new_dispatch() -> None:
    catalog = _catalog()
    publisher = _Publisher()
    start = StartDiscovery(cast(CatalogRepository, catalog), publisher, FixedClock(NOW))

    first = start.execute(SOURCE_ID, idempotency_key="discovery:same", context=CONTEXT)
    replay = start.execute(SOURCE_ID, idempotency_key="discovery:same", context=CONTEXT)

    assert first.created and not replay.created
    assert replay.run.id == first.run.id
    assert len(catalog.requests) == 1 and len(publisher.publications) == 1


@pytest.mark.integration
def test_worker_validates_checksum_claims_once_and_duplicate_delivery_is_no_op() -> None:
    catalog = _catalog()
    publisher = _Publisher()
    submitted = StartDiscovery(
        cast(CatalogRepository, catalog), publisher, FixedClock(NOW)
    ).execute(SOURCE_ID, idempotency_key="discovery:delivery", context=CONTEXT)
    handler = Layer1OperationTaskHandler(
        cast(CatalogRepository, catalog),
        cast(CredentialResolver, object()),
        cast(PostgresqlConnector, object()),
        FixedClock(NOW + timedelta(seconds=1)),
    )
    message = _message(publisher.publications[0])

    first = handler.execute(message, execution_token=submitted.run.id)
    duplicate = handler.execute(message, execution_token=submitted.run.id)
    invalid = handler.execute(
        {**message, "request_checksum": "f" * 64}, execution_token=submitted.run.id
    )

    assert first.status == "claimed" and first.effective_result
    assert duplicate.status == "duplicate" and not duplicate.effective_result
    assert invalid.status == "conflict" and not invalid.effective_result
    assert catalog.runs[submitted.run.id].execution_attempt_count == 1
