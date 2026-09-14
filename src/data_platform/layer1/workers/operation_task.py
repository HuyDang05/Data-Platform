"""Validated worker for durable Layer 1 operations."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import PostgresqlConnector
from data_platform.layer1.application.ports.credentials import CredentialResolver
from data_platform.layer1.application.use_cases.execute_operation import ExecuteDiscovery
from data_platform.layer1.contracts.errors import (
    DependencyUnavailableError,
    InternalLayer1Error,
    Layer1Error,
)
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.domain.operation import OperationRun, OperationType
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
        credential_resolver: CredentialResolver,
        connector: PostgresqlConnector,
        clock: Clock,
        *,
        max_attempts: int = 2,
        discovery_executor: ExecuteDiscovery | None = None,
    ) -> None:
        if max_attempts != 2:
            raise ValueError("connection tests allow exactly two execution attempts")
        self._repository = repository
        self._credentials = credential_resolver
        self._connector = connector
        self._clock = clock
        self._max_attempts = max_attempts
        self._discovery_executor = discovery_executor

    def execute(
        self, raw_message: Mapping[str, object], *, execution_token: UUID
    ) -> OperationWorkerOutcome:
        try:
            message = Layer1OperationTaskV1.model_validate(raw_message)
        except ValidationError:
            return OperationWorkerOutcome("rejected", None, 0)
        if message.run_id != execution_token:
            return OperationWorkerOutcome("rejected", message.run_id, 0)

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
            if self._discovery_executor is None:
                return OperationWorkerOutcome("claimed", run.id, run.execution_attempt_count, True)
            discovery = self._discovery_executor.execute(run, execution_token=execution_token)
            if discovery.status == "retry":
                raise WorkerRetryRequested(1)
            return OperationWorkerOutcome(
                discovery.status,
                run.id,
                run.execution_attempt_count,
                discovery.effective_result,
            )
        try:
            with self._repository.transaction() as unit:
                source = unit.get_source(message.tenant_id, message.source_id)
                configuration = unit.get_configuration(
                    message.tenant_id, message.source_id, message.configuration_version
                )
                scope = (
                    unit.get_scope(
                        message.tenant_id,
                        message.source_id,
                        source.current_scope_version,
                    )
                    if source is not None
                    else None
                )
            if source is None or configuration is None or scope is None:
                raise InternalLayer1Error("Source operation input is unavailable")
            credential = self._credentials.resolve(configuration.credential_ref)
            observation = self._connector.test_connection(
                configuration,
                credential,
                scope,
                deadline_at=run.deadline_at,
            )
            completed_at = self._clock.now()
            if completed_at >= run.deadline_at:
                raise DependencyUnavailableError("Connection test deadline was exceeded")
            result: dict[str, object] = {
                "connected": True,
                "database_name": observation.database_name,
                "server_version": observation.server_version or "unknown",
                "tested_at": observation.tested_at.isoformat(),
            }
        except Layer1Error as error:
            if (
                error.retryable
                and run.execution_attempt_count < self._max_attempts
                and self._clock.now() < run.deadline_at
            ):
                with self._repository.transaction() as unit:
                    requeued = unit.requeue_operation(
                        run.tenant_id,
                        run.id,
                        execution_token=execution_token,
                        expected_row_version=run.row_version,
                        now=self._clock.now(),
                    )
                if requeued:
                    raise WorkerRetryRequested(1) from error
                return OperationWorkerOutcome(
                    "duplicate", run.id, run.execution_attempt_count, False
                )
            effective = self._complete_failure(run, execution_token, error)
            return OperationWorkerOutcome(
                "failed" if effective else "duplicate",
                run.id,
                run.execution_attempt_count,
                effective,
            )
        except Exception:
            effective = self._complete_failure(run, execution_token, InternalLayer1Error())
            return OperationWorkerOutcome(
                "failed" if effective else "duplicate",
                run.id,
                run.execution_attempt_count,
                effective,
            )

        with self._repository.transaction() as unit:
            effective = unit.complete_connection_success(
                run.tenant_id,
                run.id,
                execution_token=execution_token,
                expected_row_version=run.row_version,
                result=result,
                now=completed_at,
            )
        return OperationWorkerOutcome(
            "succeeded" if effective else "duplicate",
            run.id,
            run.execution_attempt_count,
            effective,
        )

    def _complete_failure(
        self, run: OperationRun, execution_token: UUID, error: Layer1Error
    ) -> bool:
        with self._repository.transaction() as unit:
            return unit.complete_connection_failure(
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
