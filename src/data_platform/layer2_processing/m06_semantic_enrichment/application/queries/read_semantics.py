from collections.abc import Sequence
from typing import Any

from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    UnitOfWorkFactory,
)

_READABLE = frozenset(
    {
        "batches",
        "batch_pages",
        "artifacts",
        "payloads",
        "policies",
        "invocations",
        "review_applications",
    }
)


class ReadSemantics:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        if collection not in _READABLE:
            raise ValueError("unsupported semantic query collection")
        with self._uow_factory() as uow:
            return uow.store.get(collection, organization_id, object_id)

    def get_many(
        self, collection: str, organization_id: str, object_ids: Sequence[str]
    ) -> dict[str, Any]:
        """Bulk exact read (one round trip per 5 000 identities)."""
        if collection not in _READABLE:
            raise ValueError("unsupported semantic query collection")
        if not object_ids:
            return {}
        with self._uow_factory() as uow:
            return dict(uow.store.get_many(collection, organization_id, tuple(object_ids)))

    def list(self, collection: str, organization_id: str, *, limit: int = 500) -> tuple[Any, ...]:
        if limit < 1 or limit > 500:
            raise ValueError("query limit must be 1..500")
        with self._uow_factory() as uow:
            return uow.store.list_collection(collection, organization_id, limit=limit)


__all__ = ["ReadSemantics"]
