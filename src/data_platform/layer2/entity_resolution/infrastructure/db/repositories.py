from collections import defaultdict
from threading import RLock
from typing import Any

from data_platform.layer2.entity_resolution.public.v1 import (
    EntityResolutionBatchPageV1,
    EntityResolutionBatchReadRequestV1,
    EntityResolutionBatchReferenceV1,
)


class InMemoryResolutionStore:
    def __init__(self) -> None:
        self.lock = RLock()
        self.collections: dict[str, dict[tuple[str, str], Any]] = defaultdict(dict)
        self.heads: dict[tuple[str, str], Any] = {}
        self.batches: dict[tuple[str, str], EntityResolutionBatchReferenceV1] = {}
        self.pages: dict[tuple[str, str, str | None], EntityResolutionBatchPageV1] = {}

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        return self.collections[collection].get((organization_id, object_id))

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        with self.lock:
            key = (organization_id, object_id)
            existing = self.collections[collection].get(key)
            if existing is not None and existing != value:
                raise ValueError("append-only identity collision")
            self.collections[collection][key] = value

    def compare_and_swap(
        self, organization_id: str, entity_id: str, expected: str | None, value: Any
    ) -> None:
        with self.lock:
            current = self.heads.get((organization_id, entity_id))
            current_checksum = None if current is None else current.checksum
            if current_checksum != expected:
                raise ValueError("stale entity head")
            self.heads[(organization_id, entity_id)] = value

    def get_batch(
        self, organization_id: str, batch_id: str
    ) -> EntityResolutionBatchReferenceV1 | None:
        return self.batches.get((organization_id, batch_id))

    def read_page(
        self, request: EntityResolutionBatchReadRequestV1
    ) -> EntityResolutionBatchPageV1 | None:
        batch = self.batches.get((request.organization_id, str(request.batch_id)))
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        return self.pages.get((request.organization_id, str(request.batch_id), request.cursor))
