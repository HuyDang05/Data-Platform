"""Read ProcessingPlanView through a bootstrap-supplied callable. No HTTP loopback."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from data_platform.layer1.contracts.v7.processing_plan import ProcessingPlanView
from data_platform.layer2.application.ports.processing_plan_reader import ProcessingPlanDocument
from data_platform.layer2.infrastructure.layer1.plan_mapper import plan_document_from_view

PlanViewFetcher = Callable[[str, UUID, int], ProcessingPlanView | None]


class ViewBackedProcessingPlanReader:
    def __init__(self, fetch_view: PlanViewFetcher) -> None:
        self._fetch_view = fetch_view

    def read(
        self,
        tenant_id: str,
        plan_id: UUID,
        *,
        version: int,
    ) -> ProcessingPlanDocument | None:
        view = self._fetch_view(tenant_id, plan_id, version)
        if view is None:
            return None
        return plan_document_from_view(view)
