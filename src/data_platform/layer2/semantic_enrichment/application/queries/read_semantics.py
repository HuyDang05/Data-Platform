"""Exact M06 query services over owned persistence."""

from typing import Any

from data_platform.layer2.semantic_enrichment.ports.persistence import UnitOfWorkFactory


class ReadSemantics:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        allowed = {
            "batches",
            "batch_pages",
            "artifacts",
            "policies",
            "invocations",
            "review_applications",
        }
        if collection not in allowed:
            raise ValueError("unsupported semantic query collection")
        with self._uow_factory() as uow:
            return uow.store.get(collection, organization_id, object_id)

    def list(self, collection: str, organization_id: str, *, limit: int = 500) -> tuple[Any, ...]:
        if limit < 1 or limit > 500:
            raise ValueError("query limit must be 1..500")
        with self._uow_factory() as uow:
            return uow.store.list_collection(collection, organization_id, limit=limit)


__all__ = ["ReadSemantics"]
