"""Tenant-scoped bounded run queries."""

from data_platform.layer2_processing.m01_processing_workflow.application.models import Page
from data_platform.layer2_processing.m01_processing_workflow.ports import UnitOfWorkFactory


class ReadRuns:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 100
    ) -> Page:
        bounded = max(1, min(limit, 200))
        with self._uow_factory() as uow:
            return uow.store.page_runs(organization_id, cursor=cursor, limit=bounded)


__all__ = ["ReadRuns"]
