"""Bounded organization-scoped projections."""

from data_platform.layer2_processing.m01_processing_workflow.ports.persistence import (
    Page,
    WorkflowStore,
)


class WorkflowProjectionReader:
    def __init__(self, store: WorkflowStore) -> None:
        self._store = store

    def runs(self, organization_id: str, *, cursor: str | None = None, limit: int = 100) -> Page:
        return self._store.page_runs(organization_id, cursor=cursor, limit=max(1, min(limit, 200)))


__all__ = ["WorkflowProjectionReader"]
