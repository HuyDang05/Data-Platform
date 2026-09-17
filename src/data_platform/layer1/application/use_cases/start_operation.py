"""Durable operation submission and reference-only dispatch."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
    OperationPublisher,
)
from data_platform.layer1.contracts.errors import ConflictError, ResourceNotFoundError
from data_platform.layer1.domain.operation import (
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
    operation_request_fingerprint,
)
from data_platform.layer1.domain.source import SourceHealth, SourceLifecycle
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class StartOperationResult:
    run: OperationRun
    created: bool


class StartConnectionTest:
    def __init__(
        self,
        repository: CatalogRepository,
        publisher: OperationPublisher,
        clock: Clock,
        *,
        deadline_seconds: int = 30,
    ) -> None:
        if not 1 <= deadline_seconds <= 30:
            raise ValueError("connection deadline must be within 30 seconds")
        self._repository = repository
        self._publisher = publisher
        self._clock = clock
        self._deadline = timedelta(seconds=deadline_seconds)

    def execute(
        self,
        source_id: UUID,
        *,
        idempotency_key: str,
        context: AccessContext,
    ) -> StartOperationResult:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            source = unit.lock_source(context.tenant_id, source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            fingerprint = operation_request_fingerprint(
                OperationType.CONNECTION_TEST,
                source.current_configuration_version,
                None,
            )
            existing_request = unit.get_operation_request(
                context.tenant_id,
                source.id,
                OperationType.CONNECTION_TEST,
                idempotency_key,
            )
            if existing_request is not None:
                if existing_request.request_fingerprint != fingerprint:
                    raise ConflictError(
                        "Idempotency key was used for different connection input",
                        details={"field": "idempotency_key"},
                    )
                existing = unit.get_operation(context.tenant_id, existing_request.run_id)
                if existing is None:
                    raise ResourceNotFoundError("Operation run not found")
                return StartOperationResult(existing, False)

            active = unit.find_active_operation(
                context.tenant_id, source.id, OperationType.CONNECTION_TEST
            )
            if active is not None:
                alias = OperationRequest(
                    tenant_id=context.tenant_id,
                    source_id=source.id,
                    operation_type=OperationType.CONNECTION_TEST,
                    idempotency_key=idempotency_key,
                    request_fingerprint=fingerprint,
                    run_id=active.id,
                    created_at=now,
                )
                unit.add_operation_request(alias)
                return StartOperationResult(active, False)

            run = OperationRun.queued(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.CONNECTION_TEST,
                configuration_version=source.current_configuration_version,
                scope_version=None,
                correlation_id=context.correlation_id,
                created_at=now,
                deadline_at=now + self._deadline,
            )
            request = OperationRequest(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.CONNECTION_TEST,
                idempotency_key=idempotency_key,
                request_fingerprint=run.request_fingerprint,
                run_id=run.id,
                created_at=now,
            )
            unit.add_operation(request, run)

        try:
            outcome = self._publisher.publish(
                OperationPublication(
                    run=run,
                    environment_id=context.environment_id,
                    idempotency_key=idempotency_key,
                )
            )
        except Exception:
            outcome = DispatchOutcome(confirmed=False, attempts=1)
        with self._repository.transaction() as unit:
            dispatched = unit.record_dispatch(
                context.tenant_id,
                run.id,
                confirmed=outcome.confirmed,
                attempts=outcome.attempts,
                now=self._clock.now(),
            )
        return StartOperationResult(dispatched, True)


class StartDiscovery:
    """Accept a discovery only from a healthy, current connection gate."""

    def __init__(
        self,
        repository: CatalogRepository,
        publisher: OperationPublisher,
        clock: Clock,
        *,
        deadline_seconds: int = 120,
    ) -> None:
        if not 1 <= deadline_seconds <= 120:
            raise ValueError("discovery deadline must be within 120 seconds")
        self._repository = repository
        self._publisher = publisher
        self._clock = clock
        self._deadline = timedelta(seconds=deadline_seconds)

    def execute(
        self,
        source_id: UUID,
        *,
        idempotency_key: str,
        context: AccessContext,
    ) -> StartOperationResult:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            source = unit.lock_source(context.tenant_id, source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            scope = unit.get_scope(context.tenant_id, source.id, source.current_scope_version)
            if scope is None:
                raise ConflictError("Source discovery scope is unavailable")
            fingerprint = operation_request_fingerprint(
                OperationType.DISCOVERY,
                source.current_configuration_version,
                scope.version_number,
            )
            existing_request = unit.get_operation_request(
                context.tenant_id,
                source.id,
                OperationType.DISCOVERY,
                idempotency_key,
            )
            if existing_request is not None:
                if existing_request.request_fingerprint != fingerprint:
                    raise ConflictError(
                        "Idempotency key was used for different discovery input",
                        details={"field": "idempotency_key"},
                    )
                existing = unit.get_operation(context.tenant_id, existing_request.run_id)
                if existing is None:
                    raise ResourceNotFoundError("Operation run not found")
                return StartOperationResult(existing, False)

            if (
                source.lifecycle is not SourceLifecycle.ACTIVE
                or source.health is not SourceHealth.HEALTHY
                or source.latest_connection_run_id is None
            ):
                raise ConflictError("Source requires a successful current connection test")
            connection_run = unit.get_operation(context.tenant_id, source.latest_connection_run_id)
            if (
                connection_run is None
                or connection_run.source_id != source.id
                or connection_run.operation_type is not OperationType.CONNECTION_TEST
                or connection_run.state is not OperationState.SUCCEEDED
                or connection_run.configuration_version != source.current_configuration_version
            ):
                raise ConflictError("Source connection test is not valid for current configuration")

            active = unit.find_active_operation(
                context.tenant_id, source.id, OperationType.DISCOVERY
            )
            if active is not None:
                if active.request_fingerprint != fingerprint:
                    raise ConflictError(
                        "A discovery is already active for different input",
                        details={
                            "field": "idempotency_key",
                            "run_id": str(active.id),
                        },
                    )
                unit.add_operation_request(
                    OperationRequest(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        operation_type=OperationType.DISCOVERY,
                        idempotency_key=idempotency_key,
                        request_fingerprint=fingerprint,
                        run_id=active.id,
                        created_at=now,
                    )
                )
                return StartOperationResult(active, False)

            run = OperationRun.queued(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.DISCOVERY,
                configuration_version=source.current_configuration_version,
                scope_version=scope.version_number,
                correlation_id=context.correlation_id,
                created_at=now,
                deadline_at=now + self._deadline,
            )
            unit.add_operation(
                OperationRequest(
                    tenant_id=context.tenant_id,
                    source_id=source.id,
                    operation_type=OperationType.DISCOVERY,
                    idempotency_key=idempotency_key,
                    request_fingerprint=run.request_fingerprint,
                    run_id=run.id,
                    created_at=now,
                ),
                run,
            )

        try:
            outcome = self._publisher.publish(
                OperationPublication(
                    run=run,
                    environment_id=context.environment_id,
                    idempotency_key=idempotency_key,
                )
            )
        except Exception:
            outcome = DispatchOutcome(confirmed=False, attempts=1)
        with self._repository.transaction() as unit:
            dispatched = unit.record_dispatch(
                context.tenant_id,
                run.id,
                confirmed=outcome.confirmed,
                attempts=outcome.attempts,
                now=self._clock.now(),
            )
        return StartOperationResult(dispatched, True)
