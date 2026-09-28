"""Read ProcessingPlan v1 for Layer 2 handoff."""

from __future__ import annotations

from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.domain.processing_plan import ProcessingPlan
from data_platform.shared.contracts.access import AccessContext


class GetProcessingPlan:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self, plan_id: UUID, context: AccessContext, *, version: int | None = None
    ) -> ProcessingPlan:
        with self._repository.transaction() as unit:
            plan = unit.get_processing_plan(context.tenant_id, plan_id, version=version)
        if plan is None:
            raise ResourceNotFoundError("ProcessingPlan was not found")
        return plan
