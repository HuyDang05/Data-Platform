"""F003/US5 same-key, concurrent start, duplicate delivery, and pinned-input tests."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from threading import RLock
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository, OperationClaim
from data_platform.layer1.application.ports.connector import CapabilityConnector
from data_platform.layer1.application.ports.credentials import (
    CredentialResolverRegistry,
    ResolvedHttpCredential,
)
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
)
from data_platform.layer1.application.use_cases.execute_operation import ExecuteCapabilityDiscovery
from data_platform.layer1.application.use_cases.start_operation import StartDiscovery
from data_platform.layer1.domain.operation import (
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
)
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    OpenApiSourceConfiguration,
    ProtocolSourceConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_discovery_submission import _message

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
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
    configurations: dict[int, ProtocolSourceConfiguration]
    scopes: dict[int, CapabilityDiscoveryScope]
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

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> ProtocolSourceConfiguration | None:
        item = self.configurations.get(version)
        if item is None or (item.tenant_id, item.source_id) != (tenant_id, source_id):
            return None
        return item

    def get_scope(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> CapabilityDiscoveryScope | None:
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

    def requeue_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool:
        return False

    def complete_discovery_failure(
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
        run = self.get_operation(tenant_id, run_id)
        if (
            run is None
            or run.state is not OperationState.RUNNING
            or run.execution_token != execution_token
            or run.row_version != expected_row_version
        ):
            return False
        self.runs[run.id] = run.fail(code=code, message=message, retryable=retryable, now=now)
        return True


def _configuration(version: int) -> ProtocolSourceConfiguration:
    return OpenApiSourceConfiguration(
        profile="3.1.1",
        document_reference_kind="MANAGED_OBJECT",
        document_reference=f"managed://openapi/v{version}.yaml",
        service_base_url_override=None,
        credential_ref="local://rest-demo",
        allowed_origins=("https://fixtures.data-platform.local",),
        allow_relative=True,
        max_document_bytes=5_242_880,
        max_total_bytes=26_214_400,
        max_documents=20,
        max_reference_depth=32,
    ).to_protocol(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=version,
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )


def _scope(version: int = 1) -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        version_number=version,
        scope_kind=ScopeKind.API_OPERATION,
        rules=(CapabilityScopeRule(effect=ScopeEffect.ALLOW, path_pattern="/**"),),
        created_by=CONTEXT.actor_id,
        created_at=NOW,
    )


def _catalog() -> _Catalog:
    configuration = _configuration(1)
    source = RegisteredSource.register(
        tenant_id=CONTEXT.tenant_id,
        name="REST Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
    ).with_connection_result(
        configuration_version=1,
        run_id=CONNECTION_ID,
        succeeded=True,
        now=NOW,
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
            {"connected": True, "tested_at": NOW.isoformat(), "profile": "3.1.1"},
            now=NOW - timedelta(seconds=1),
        )
    )
    return _Catalog(source, {1: configuration}, {1: _scope()}, {connection.id: connection})


@pytest.mark.integration
def test_same_key_replay_returns_the_same_rest_discovery_run() -> None:
    catalog = _catalog()
    start = StartDiscovery(cast(CatalogRepository, catalog), _Publisher(), FixedClock(NOW))
    first = start.execute(SOURCE_ID, idempotency_key="rest-same-key-1", context=CONTEXT)
    replay = start.execute(SOURCE_ID, idempotency_key="rest-same-key-1", context=CONTEXT)

    assert first.created and not replay.created
    assert first.run.id == replay.run.id
    assert first.run.configuration_version == 1


@pytest.mark.integration
def test_concurrent_equivalent_keys_share_one_run_and_one_dispatch() -> None:
    catalog = _catalog()
    publisher = _Publisher()
    start = StartDiscovery(cast(CatalogRepository, catalog), publisher, FixedClock(NOW))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = tuple(
            pool.map(
                lambda key: start.execute(SOURCE_ID, idempotency_key=key, context=CONTEXT),
                ("rest-race-key-a", "rest-race-key-b"),
            )
        )

    assert len({result.run.id for result in results}) == 1
    assert sum(result.created for result in results) == 1
    assert len(publisher.publications) == 1


def _running_discovery() -> OperationRun:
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


@pytest.mark.integration
def test_duplicate_worker_delivery_is_a_noop_after_terminal() -> None:
    running = _running_discovery()
    terminal = running.succeed({"result_type": "REST_DISCOVERY", "complete": True}, now=NOW)
    executor = MagicMock()
    executor.execute.return_value = type(
        "Outcome", (), {"status": "succeeded", "effective_result": True}
    )()
    unit = MagicMock()
    unit.claim_operation.side_effect = (
        OperationClaim("claimed", running),
        OperationClaim("terminal", terminal),
    )
    unit.get_source.return_value = _catalog().source
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    handler = Layer1OperationTaskHandler(
        cast(CatalogRepository, repository),
        CredentialResolverRegistry({}),
        MagicMock(),
        FixedClock(NOW + timedelta(seconds=2)),
        discovery_executors={SourceType.REST_API: executor},
    )
    publication = MagicMock(run=running, environment_id=CONTEXT.environment_id)
    publication.idempotency_key = "rest-worker-delivery"
    message = _message(publication)

    first = handler.execute(message, execution_token=running.id)
    duplicate = handler.execute(message, execution_token=running.id)

    assert first.status == "succeeded"
    assert duplicate.status == "terminal" and not duplicate.effective_result
    executor.execute.assert_called_once()


@pytest.mark.integration
def test_rotated_current_config_does_not_change_pinned_run_input() -> None:
    catalog = _catalog()
    start = StartDiscovery(cast(CatalogRepository, catalog), _Publisher(), FixedClock(NOW))
    queued = start.execute(SOURCE_ID, idempotency_key="rest-pinned-v1", context=CONTEXT)
    catalog.configurations[2] = _configuration(2)
    catalog.source = replace(catalog.source, current_configuration_version=2, row_version=2)
    running = queued.run.start(execution_token=queued.run.id, now=NOW + timedelta(seconds=1))
    catalog.runs[running.id] = running
    connector = MagicMock(spec=CapabilityConnector)
    seen: dict[str, object] = {}

    def collect(
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> None:
        seen["reference"] = configuration.logical_reference
        seen["credential_headers"] = dict(credential.headers)
        raise RuntimeError("stop after pin assertion")

    connector.collect_metadata.side_effect = collect

    class _Resolver:
        def resolve(self, credential_ref: str | None) -> ResolvedHttpCredential:
            return ResolvedHttpCredential(headers={"Authorization": "Bearer v1-token"})

    executor = ExecuteCapabilityDiscovery(
        cast(CatalogRepository, catalog),
        CredentialResolverRegistry({SourceType.REST_API: _Resolver()}),
        connector,
        FixedClock(NOW + timedelta(seconds=2)),
    )

    outcome = executor.execute(running, execution_token=running.id)

    assert seen["reference"] == "managed://openapi/v1.yaml"
    assert outcome.status in {"failed", "duplicate"}
