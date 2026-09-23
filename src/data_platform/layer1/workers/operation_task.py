"""Validated worker for durable Layer 1 operations."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import (
    ConnectorRegistry,
    PostgresqlConnector,
)
from data_platform.layer1.application.ports.credentials import (
    CredentialResolver,
    CredentialResolverRegistry,
)
from data_platform.layer1.application.use_cases.execute_operation import (
    ExecuteCapabilityDiscovery,
    ExecuteConnectionTest,
    ExecuteDiscovery,
    ExecuteFileDiscovery,
)
from data_platform.layer1.contracts.errors import (
    ConnectorNotRegisteredError,
    InternalLayer1Error,
    Layer1Error,
)
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.source import SourceType
from data_platform.layer1.workers.catalog_publish_task import CatalogPublishTaskHandler
from data_platform.layer1.workers.classify_asset_task import ClassifyAssetTaskHandler
from data_platform.layer1.workers.index_document_task import IndexDocumentTaskHandler
from data_platform.shared.kernel.clock import Clock


class WorkerRetryRequested(Exception):
    """Signal that a transient attempt was durably returned to the queue."""

    def __init__(self, countdown: int) -> None:
        super().__init__("transient Layer 1 operation failure")
        self.countdown = countdown


@dataclass(frozen=True, slots=True)
class OperationWorkerOutcome:
    status: str
    run_id: UUID | None
    attempt: int
    effective_result: bool = False


class Layer1OperationTaskHandler:
    """Validate, claim, and execute Layer 1 operation messages."""

    def __init__(
        self,
        repository: CatalogRepository,
        credential_resolver: CredentialResolver | CredentialResolverRegistry,
        connector: PostgresqlConnector | ConnectorRegistry,
        clock: Clock,
        *,
        max_attempts: int = 2,
        discovery_executor: ExecuteDiscovery | None = None,
        discovery_executors: Mapping[
            SourceType, ExecuteDiscovery | ExecuteFileDiscovery | ExecuteCapabilityDiscovery
        ]
        | None = None,
        connection_test_executor: ExecuteConnectionTest | None = None,
        index_document_executor: IndexDocumentTaskHandler | None = None,
        classify_asset_executor: ClassifyAssetTaskHandler | None = None,
        catalog_publish_executor: CatalogPublishTaskHandler | None = None,
    ) -> None:
        if max_attempts != 2:
            raise ValueError("connection tests allow exactly two execution attempts")
        self._repository = repository
        self._credentials = (
            credential_resolver
            if isinstance(credential_resolver, CredentialResolverRegistry)
            else CredentialResolverRegistry({SourceType.POSTGRESQL: credential_resolver})
        )
        self._connectors = (
            connector
            if isinstance(connector, ConnectorRegistry)
            else ConnectorRegistry({SourceType.POSTGRESQL: lambda: connector})
        )
        self._clock = clock
        self._max_attempts = max_attempts
        self._discovery_executors = dict(discovery_executors or {})
        if discovery_executor is not None:
            self._discovery_executors.setdefault(SourceType.POSTGRESQL, discovery_executor)
        self._connection_test_executor = connection_test_executor or ExecuteConnectionTest(
            repository,
            self._credentials,
            self._connectors,
            clock,
            max_attempts=max_attempts,
        )
        self._index_document_executor = index_document_executor or IndexDocumentTaskHandler()
        self._classify_asset_executor = classify_asset_executor or ClassifyAssetTaskHandler()
        self._catalog_publish_executor = catalog_publish_executor or CatalogPublishTaskHandler()

    def execute(
        self, raw_message: Mapping[str, object], *, execution_token: UUID
    ) -> OperationWorkerOutcome:
        if str(raw_message.get("operation", "")) == "catalog_publish":
            try:
                catalog_message = CatalogPublicationTaskV7.model_validate(raw_message)
            except ValidationError:
                return OperationWorkerOutcome("rejected", None, 0)
            if catalog_message.publication_id != execution_token:
                return OperationWorkerOutcome("rejected", catalog_message.publication_id, 0)
            return self._catalog_publish_executor.execute(catalog_message)
        try:
            message: Layer1OperationTaskV1 | Layer1OperationTaskV2 | Layer1OperationTaskV3 = (
                Layer1OperationTaskV1.model_validate(raw_message)
            )
        except ValidationError:
            try:
                message = Layer1OperationTaskV2.model_validate(raw_message)
            except ValidationError:
                try:
                    message = Layer1OperationTaskV3.model_validate(raw_message)
                except ValidationError:
                    return OperationWorkerOutcome("rejected", None, 0)
        if message.run_id != execution_token:
            return OperationWorkerOutcome("rejected", message.run_id, 0)

        if isinstance(message, Layer1OperationTaskV3):
            return self._execute_classify_asset(message, execution_token=execution_token)

        if isinstance(message, Layer1OperationTaskV2):
            return self._execute_index_document(message, execution_token=execution_token)

        operation_type = OperationType(message.operation)

        with self._repository.transaction() as unit:
            claim = unit.claim_operation(
                message.tenant_id,
                message.run_id,
                source_id=message.source_id,
                operation_type=operation_type,
                request_fingerprint=message.request_checksum,
                execution_token=execution_token,
                now=self._clock.now(),
                max_attempts=self._max_attempts,
            )
        if claim.outcome != "claimed" or claim.run is None:
            attempt = claim.run.execution_attempt_count if claim.run is not None else 0
            return OperationWorkerOutcome(claim.outcome, message.run_id, attempt)

        run = claim.run
        if operation_type is OperationType.DISCOVERY:
            with self._repository.transaction() as unit:
                discovery_source = unit.get_source(message.tenant_id, message.source_id)
            if discovery_source is None:
                effective = self._complete_failure(
                    run,
                    execution_token,
                    InternalLayer1Error("Source operation input is unavailable"),
                )
                return OperationWorkerOutcome(
                    "failed" if effective else "duplicate",
                    run.id,
                    run.execution_attempt_count,
                    effective,
                )
            discovery_executor = self._discovery_executors.get(discovery_source.source_type)
            if discovery_executor is None:
                if discovery_source.source_type in {SourceType.REST_API, SourceType.MCP}:
                    effective = self._complete_failure(
                        run,
                        execution_token,
                        ConnectorNotRegisteredError(discovery_source.source_type.value),
                    )
                    return OperationWorkerOutcome(
                        "failed" if effective else "duplicate",
                        run.id,
                        run.execution_attempt_count,
                        effective,
                    )
                return OperationWorkerOutcome("claimed", run.id, run.execution_attempt_count, True)
            discovery = discovery_executor.execute(run, execution_token=execution_token)
            if discovery.status == "retry":
                raise WorkerRetryRequested(1)
            return OperationWorkerOutcome(
                discovery.status,
                run.id,
                run.execution_attempt_count,
                discovery.effective_result,
            )
        connection_test = self._connection_test_executor.execute(
            run, execution_token=execution_token
        )
        if connection_test.status == "retry":
            raise WorkerRetryRequested(1)
        return OperationWorkerOutcome(
            connection_test.status,
            run.id,
            run.execution_attempt_count,
            connection_test.effective_result,
        )

    def _execute_index_document(
        self, message: Layer1OperationTaskV2, *, execution_token: UUID
    ) -> OperationWorkerOutcome:
        with self._repository.transaction() as unit:
            claim = unit.claim_operation(
                message.tenant_id,
                message.run_id,
                source_id=message.source_id,
                operation_type=OperationType.INDEX_DOCUMENT,
                request_fingerprint=message.request_checksum,
                execution_token=execution_token,
                now=self._clock.now(),
                max_attempts=self._max_attempts,
            )
        if claim.outcome != "claimed" or claim.run is None:
            attempt = claim.run.execution_attempt_count if claim.run is not None else 0
            return OperationWorkerOutcome(claim.outcome, message.run_id, attempt)
        return self._index_document_executor.execute(claim.run, message)

    def _execute_classify_asset(
        self, message: Layer1OperationTaskV3, *, execution_token: UUID
    ) -> OperationWorkerOutcome:
        with self._repository.transaction() as unit:
            claim = unit.claim_operation(
                message.tenant_id,
                message.run_id,
                source_id=message.source_id,
                operation_type=OperationType.CLASSIFY_ASSET,
                request_fingerprint=message.request_checksum,
                execution_token=execution_token,
                now=self._clock.now(),
                max_attempts=self._max_attempts,
            )
        if claim.outcome != "claimed" or claim.run is None:
            attempt = claim.run.execution_attempt_count if claim.run is not None else 0
            return OperationWorkerOutcome(claim.outcome, message.run_id, attempt)
        return self._classify_asset_executor.execute(claim.run, message)

    def _complete_failure(
        self, run: OperationRun, execution_token: UUID, error: Layer1Error
    ) -> bool:
        with self._repository.transaction() as unit:
            complete = (
                unit.complete_discovery_failure
                if run.operation_type is OperationType.DISCOVERY
                else unit.complete_connection_failure
            )
            return complete(
                run.tenant_id,
                run.id,
                execution_token=execution_token,
                expected_row_version=run.row_version,
                code=error.code,
                message=error.message,
                retryable=False,
                now=self._clock.now(),
            )


def register_operation_task(
    app: Celery,
    handler: Layer1OperationTaskHandler,
    *,
    task_name: str,
    soft_time_limit: float,
    hard_time_limit: float,
) -> Task:
    """Register the single Layer 1 operation consumer on the shared app."""

    @app.task(  # type: ignore[untyped-decorator]
        bind=True,
        name=task_name,
        acks_late=True,
        reject_on_worker_lost=True,
        ignore_result=True,
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
        max_retries=1,
    )
    def run(task: Task, message: Mapping[str, object]) -> dict[str, object]:
        try:
            execution_token = UUID(str(task.request.id))
        except ValueError:
            return {"status": "rejected", "error_code": "EXECUTION_TOKEN_INVALID"}
        try:
            outcome = handler.execute(message, execution_token=execution_token)
        except WorkerRetryRequested as retry:
            raise task.retry(countdown=retry.countdown, max_retries=1) from retry
        return {
            "status": outcome.status,
            "run_id": str(outcome.run_id) if outcome.run_id else None,
            "attempt": outcome.attempt,
            "effective_result": outcome.effective_result,
        }

    return run
