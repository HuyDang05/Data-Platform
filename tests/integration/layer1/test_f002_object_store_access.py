"""F002/US2 object-store access testing integration."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from botocore.exceptions import ClientError  # type: ignore[import-untyped]

from data_platform.layer1.application.ports.catalog import CatalogUnitOfWork, OperationClaim
from data_platform.layer1.application.ports.connector import (
    ConnectorRegistry,
)
from data_platform.layer1.application.ports.credentials import (
    CredentialResolverRegistry,
)
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
    OperationPublisher,
)
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.start_operation import StartConnectionTest
from data_platform.layer1.application.use_cases.update_source import UpdateSourceConfiguration
from data_platform.layer1.contracts.v2.sources import (
    SourceConfigurationUpdate,
    SourceCreate,
)
from data_platform.layer1.domain.operation import (
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
)
from data_platform.layer1.domain.scope import DiscoveryScopeLike
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfigurationLike,
    SourceHealth,
    SourceLifecycle,
    SourceType,
)
from data_platform.layer1.infrastructure.object_store.connector import (
    DirectObjectStoreConnector,
)
from data_platform.layer1.infrastructure.object_store.credentials import (
    LocalObjectStoreCredentialResolver,
)
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import pdf_source_registration

NOW = datetime(2026, 9, 15, 8, 0, tzinfo=UTC)
CONTEXT = AccessContext(
    "f002-test",
    "synthetic-tenant",
    "tester",
    UUID("33333333-3333-4333-8333-333333333333"),
)


@dataclass(slots=True)
class _InMemoryCatalog:
    sources: list[RegisteredSource] = field(default_factory=list)
    configurations: list[SourceConfigurationLike] = field(default_factory=list)
    scopes: list[DiscoveryScopeLike] = field(default_factory=list)
    runs: list[OperationRun] = field(default_factory=list)
    requests: list[OperationRequest] = field(default_factory=list)
    assets: list[Any] = field(default_factory=list)

    @contextmanager
    def transaction(self) -> Iterator[CatalogUnitOfWork]:
        yield cast(CatalogUnitOfWork, self)

    def find_source_by_name(self, tenant_id: str, name: str) -> RegisteredSource | None:
        return next(
            (s for s in self.sources if s.tenant_id == tenant_id and s.normalized_name == name),
            None,
        )

    def find_source_by_endpoint(self, tenant_id: str, fingerprint: str) -> RegisteredSource | None:
        return next(
            (
                s
                for s in self.sources
                if s.tenant_id == tenant_id and s.logical_endpoint_fingerprint == fingerprint
            ),
            None,
        )

    def add_registration(
        self,
        source: RegisteredSource,
        configuration: SourceConfigurationLike,
        scope: DiscoveryScopeLike,
    ) -> None:
        self.sources.append(source)
        self.configurations.append(configuration)
        self.scopes.append(scope)

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None:
        return next(
            (s for s in self.sources if s.tenant_id == tenant_id and s.id == source_id), None
        )

    lock_source = get_source

    def list_sources(self, tenant_id: str) -> tuple[RegisteredSource, ...]:
        return tuple(s for s in self.sources if s.tenant_id == tenant_id)

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfigurationLike | None:
        return next(
            (
                c
                for c in self.configurations
                if c.tenant_id == tenant_id
                and c.source_id == source_id
                and c.version_number == version
            ),
            None,
        )

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScopeLike | None:
        return next(
            (
                s
                for s in self.scopes
                if s.tenant_id == tenant_id
                and s.source_id == source_id
                and s.version_number == version
            ),
            None,
        )

    def add_configuration(
        self, source: RegisteredSource, configuration: SourceConfigurationLike
    ) -> None:
        current = self.get_source(source.tenant_id, source.id)
        assert current is not None
        self.sources[self.sources.index(current)] = source
        self.configurations.append(configuration)

    def add_scope(self, source: RegisteredSource, scope: DiscoveryScopeLike) -> None:
        current = self.get_source(source.tenant_id, source.id)
        assert current is not None
        self.sources[self.sources.index(current)] = source
        self.scopes.append(scope)

    def get_operation_request(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType, idempotency_key: str
    ) -> OperationRequest | None:
        return next(
            (
                r
                for r in self.requests
                if r.tenant_id == tenant_id
                and r.source_id == source_id
                and r.operation_type == operation_type
                and r.idempotency_key == idempotency_key
            ),
            None,
        )

    def add_operation_request(self, request: OperationRequest) -> None:
        self.requests.append(request)

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None:
        return next(
            (
                r
                for r in self.runs
                if r.tenant_id == tenant_id
                and r.source_id == source_id
                and r.operation_type == operation_type
                and r.state in {OperationState.QUEUED, OperationState.RUNNING}
            ),
            None,
        )

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None:
        return next((r for r in self.runs if r.tenant_id == tenant_id and r.id == run_id), None)

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        self.runs.append(run)
        self.requests.append(request)

    def record_dispatch(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        confirmed: bool,
        attempts: int,
        now: datetime,
    ) -> OperationRun:
        run = self.get_operation(tenant_id, run_id)
        assert run is not None
        dispatched = run.with_dispatch(confirmed=confirmed, attempts=attempts, now=now)
        self.runs[self.runs.index(run)] = dispatched
        return dispatched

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
        claimed = run.start(execution_token=execution_token, now=now)
        self.runs[self.runs.index(run)] = claimed
        return OperationClaim("claimed", claimed)

    def complete_connection_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: dict[str, Any],
        now: datetime,
    ) -> bool:
        run = self.get_operation(tenant_id, run_id)
        if run is None or run.row_version != expected_row_version:
            return False
        completed = run.succeed(result, now=now)
        self.runs[self.runs.index(run)] = completed
        source = self.get_source(tenant_id, run.source_id)
        if source is not None:
            active = source.with_connection_result(
                configuration_version=run.configuration_version,
                run_id=run.id,
                succeeded=True,
                now=now,
            )
            self.sources[self.sources.index(source)] = active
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
        run = self.get_operation(tenant_id, run_id)
        if run is None or run.row_version != expected_row_version:
            return False
        failed = run.fail(code=code, message=message, retryable=retryable, now=now)
        self.runs[self.runs.index(run)] = failed
        source = self.get_source(tenant_id, run.source_id)
        if source is not None:
            unhealthy = source.with_connection_result(
                configuration_version=run.configuration_version,
                run_id=run.id,
                succeeded=False,
                now=now,
            )
            self.sources[self.sources.index(source)] = unhealthy
        return True


class _MockPublisher(OperationPublisher):
    def __init__(self) -> None:
        self.published: list[OperationPublication] = []

    def publish(self, publication: OperationPublication) -> DispatchOutcome:
        self.published.append(publication)
        return DispatchOutcome(confirmed=True, attempts=1)


def _operation_message(publication: OperationPublication) -> dict[str, object]:
    run = publication.run
    return {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "connection_test",
        "run_id": str(run.id),
        "source_id": str(run.source_id),
        "configuration_version": run.configuration_version,
        "scope_version": None,
        "environment_id": publication.environment_id,
        "tenant_id": run.tenant_id,
        "correlation_id": str(run.correlation_id),
        "idempotency_key": publication.idempotency_key,
        "request_checksum": run.request_fingerprint,
        "published_at": run.created_at.isoformat(),
        "deadline_at": run.deadline_at.isoformat(),
    }


class _SecretWrapper:
    def __init__(self, value: str) -> None:
        self._value = value

    def get_secret_value(self) -> str:
        return self._value


class _Settings:
    pdf_readonly_credential_ref = "local://pdf-demo-readonly"

    def __init__(self, *, granted: bool = True) -> None:
        self._granted = granted

    def pdf_readonly_access_key(self) -> _SecretWrapper:
        if not self._granted:
            raise ValueError("Credential is unavailable")
        return _SecretWrapper("minio-key")

    def pdf_readonly_secret_key(self) -> _SecretWrapper:
        if not self._granted:
            raise ValueError("Credential is unavailable")
        return _SecretWrapper("minio-secret")


@pytest.mark.integration
def test_pdf_connection_test_lifecycle_and_zero_asset_publication() -> None:
    catalog = _InMemoryCatalog()
    clock = FixedClock(NOW)
    publisher = _MockPublisher()

    # 1. Register PDF collection source -> DRAFT / UNKNOWN
    registration = RegisterSource(catalog, clock).execute(
        SourceCreate.model_validate(pdf_source_registration()),
        CONTEXT,
    )
    source = registration.source
    assert source.lifecycle is SourceLifecycle.DRAFT
    assert source.health is SourceHealth.UNKNOWN

    # 2. Start connection test -> queues run and publishes message
    starter = StartConnectionTest(catalog, publisher, clock)
    start_result = starter.execute(source.id, idempotency_key="access-test-key-1", context=CONTEXT)
    assert start_result.created is True
    assert len(publisher.published) == 1
    pub = publisher.published[0]

    # 3. Setup fake S3 client for successful access test
    fake_s3 = MagicMock()
    fake_s3.head_bucket.return_value = {}
    fake_s3.list_objects_v2.return_value = {
        "KeyCount": 1,
        "Contents": [{"Key": "documents/report.pdf"}],
    }
    fake_s3.head_object.return_value = {}

    connector = DirectObjectStoreConnector(clock, client_factory=lambda *_, **__: fake_s3)
    resolver = LocalObjectStoreCredentialResolver(_Settings())
    credential_registry = CredentialResolverRegistry({SourceType.PDF_COLLECTION: resolver})
    connector_registry = ConnectorRegistry({SourceType.PDF_COLLECTION: lambda: connector})

    handler = Layer1OperationTaskHandler(
        catalog,
        credential_registry,
        connector_registry,
        clock,
    )

    # 4. Worker executes task
    worker_message = _operation_message(pub)
    outcome = handler.execute(worker_message, execution_token=pub.run.id)

    assert outcome.status == "succeeded"
    assert outcome.effective_result is True

    # 5. Source is now ACTIVE and HEALTHY
    updated_source = catalog.get_source(CONTEXT.tenant_id, source.id)
    assert updated_source is not None
    assert updated_source.lifecycle is SourceLifecycle.ACTIVE
    assert updated_source.health is SourceHealth.HEALTHY
    assert updated_source.latest_connection_run_id == pub.run.id

    # 6. Verify zero assets published
    assert len(catalog.assets) == 0


@pytest.mark.integration
def test_pdf_connection_test_failure_sets_source_unhealthy() -> None:
    catalog = _InMemoryCatalog()
    clock = FixedClock(NOW)
    publisher = _MockPublisher()

    registration = RegisterSource(catalog, clock).execute(
        SourceCreate.model_validate(pdf_source_registration()),
        CONTEXT,
    )
    source = registration.source

    starter = StartConnectionTest(catalog, publisher, clock)
    starter.execute(source.id, idempotency_key="access-test-key-2", context=CONTEXT)
    pub = publisher.published[0]

    # S3 client returns 404 NoSuchBucket
    fake_s3 = MagicMock()
    fake_s3.head_bucket.side_effect = ClientError(
        {"Error": {"Code": "NoSuchBucket", "Message": "Bucket does not exist"}},
        "HeadBucket",
    )

    connector = DirectObjectStoreConnector(clock, client_factory=lambda *_, **__: fake_s3)
    resolver = LocalObjectStoreCredentialResolver(_Settings())
    handler = Layer1OperationTaskHandler(
        catalog,
        CredentialResolverRegistry({SourceType.PDF_COLLECTION: resolver}),
        ConnectorRegistry({SourceType.PDF_COLLECTION: lambda: connector}),
        clock,
    )

    worker_message = _operation_message(pub)
    outcome = handler.execute(worker_message, execution_token=pub.run.id)

    assert outcome.status == "failed"

    updated_source = catalog.get_source(CONTEXT.tenant_id, source.id)
    assert updated_source is not None
    assert updated_source.health is SourceHealth.UNHEALTHY
    assert len(catalog.assets) == 0


@pytest.mark.integration
def test_pdf_connection_test_uses_pinned_configuration_after_source_update() -> None:
    catalog = _InMemoryCatalog()
    clock = FixedClock(NOW)
    publisher = _MockPublisher()
    source = (
        RegisterSource(catalog, clock)
        .execute(SourceCreate.model_validate(pdf_source_registration()), CONTEXT)
        .source
    )
    queued = StartConnectionTest(catalog, publisher, clock).execute(
        source.id,
        idempotency_key="access-test-pinned",
        context=CONTEXT,
    )
    updated_document = pdf_source_registration(bucket="replacement-documents")
    UpdateSourceConfiguration(catalog, clock).execute(
        source.id,
        SourceConfigurationUpdate.model_validate(
            {
                "schema_version": "2.0",
                "producer": "contract-test",
                "configuration": updated_document["configuration"],
            }
        ),
        CONTEXT,
    )
    fake_s3 = MagicMock()
    fake_s3.head_bucket.return_value = {}
    fake_s3.list_objects_v2.return_value = {"KeyCount": 0, "Contents": []}
    handler = Layer1OperationTaskHandler(
        catalog,
        CredentialResolverRegistry(
            {SourceType.PDF_COLLECTION: LocalObjectStoreCredentialResolver(_Settings())}
        ),
        ConnectorRegistry(
            {
                SourceType.PDF_COLLECTION: lambda: DirectObjectStoreConnector(
                    clock, client_factory=lambda *_, **__: fake_s3
                )
            }
        ),
        clock,
    )

    outcome = handler.execute(
        _operation_message(publisher.published[0]), execution_token=queued.run.id
    )

    assert outcome.status == "succeeded"
    fake_s3.head_bucket.assert_called_once_with(Bucket="f002-documents")
    current = catalog.get_source(CONTEXT.tenant_id, source.id)
    assert current is not None
    assert current.current_configuration_version == 2
    assert current.lifecycle is SourceLifecycle.DRAFT
    assert current.health is SourceHealth.UNKNOWN
    assert len(catalog.assets) == 0


@pytest.mark.integration
def test_pdf_connection_test_rejects_unresolved_credential_without_object_store_call() -> None:
    catalog = _InMemoryCatalog()
    clock = FixedClock(NOW)
    publisher = _MockPublisher()
    source = (
        RegisterSource(catalog, clock)
        .execute(SourceCreate.model_validate(pdf_source_registration()), CONTEXT)
        .source
    )
    queued = StartConnectionTest(catalog, publisher, clock).execute(
        source.id,
        idempotency_key="access-test-no-credential",
        context=CONTEXT,
    )
    client_factory = MagicMock()
    handler = Layer1OperationTaskHandler(
        catalog,
        CredentialResolverRegistry(
            {
                SourceType.PDF_COLLECTION: LocalObjectStoreCredentialResolver(
                    _Settings(granted=False)
                )
            }
        ),
        ConnectorRegistry(
            {
                SourceType.PDF_COLLECTION: lambda: DirectObjectStoreConnector(
                    clock, client_factory=client_factory
                )
            }
        ),
        clock,
    )

    outcome = handler.execute(
        _operation_message(publisher.published[0]), execution_token=queued.run.id
    )

    assert outcome.status == "failed"
    run = catalog.get_operation(CONTEXT.tenant_id, queued.run.id)
    assert run is not None and run.error_code == "CONFIG_ERROR"
    client_factory.assert_not_called()
    assert len(catalog.assets) == 0
