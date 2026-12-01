"""Tenant-bounded public-value projections."""

from uuid import UUID

from data_platform.layer2_processing.m02_ingestion.domain import (
    BatchReceipt,
    Checkpoint,
)

from .repositories import InMemoryIngestionStore


class InMemoryIngestionProjection:
    def __init__(self, store: InMemoryIngestionStore) -> None:
        self._store = store

    def committed_batch(self, organization_id: str, artifact_id: UUID) -> BatchReceipt | None:
        receipt = self._store.get_batch_by_artifact(organization_id, artifact_id)
        return receipt if receipt is not None and receipt.visible else None

    def checkpoint(self, organization_id: str, session_id: UUID) -> Checkpoint | None:
        return self._store.get_checkpoint(organization_id, session_id)


__all__ = ["InMemoryIngestionProjection"]
