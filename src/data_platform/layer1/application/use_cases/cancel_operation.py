"""Tenant-scoped cancellation of an in-flight Layer 1 operation."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.domain.operation import OperationRun, OperationState
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class CancelOperationResult:
    run: OperationRun
    requested: bool


class CancelOperation:
    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def execute(self, run_id: UUID, context: AccessContext) -> CancelOperationResult:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            existing = unit.get_operation(context.tenant_id, run_id)
            if existing is None:
                raise ResourceNotFoundError("Operation run not found")
            if existing.terminal or existing.state is OperationState.CANCEL_REQUESTED:
                return CancelOperationResult(existing, False)
            updated = unit.request_cancel_operation(context.tenant_id, run_id, now=now)
            if updated is None:
                raise ResourceNotFoundError("Operation run not found")
            return CancelOperationResult(updated, updated.state is OperationState.CANCEL_REQUESTED)
