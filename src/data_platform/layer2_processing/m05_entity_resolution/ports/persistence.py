from collections.abc import Sequence
from typing import Any, Protocol

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    EntityResolutionBatchPageV1,
    EntityResolutionBatchReadRequestV1,
    EntityResolutionBatchReferenceV1,
)


class ResolutionStore(Protocol):
    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None: ...
    def get_many(
        self, collection: str, organization_id: str, object_ids: Sequence[str]
    ) -> dict[str, Any]: ...
    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None: ...
    def append_many(
        self,
        collection: str,
        organization_id: str,
        values: Sequence[tuple[str, Any]],
    ) -> None: ...
    def upsert(self, collection: str, organization_id: str, object_id: str, value: Any) -> None: ...
    def upsert_many(
        self,
        collection: str,
        organization_id: str,
        values: Sequence[tuple[str, Any]],
    ) -> None: ...
    def list_collection(
        self, collection: str, organization_id: str, *, limit: int = 500
    ) -> tuple[Any, ...]: ...
    def compare_and_swap(
        self, organization_id: str, entity_id: str, expected: str | None, value: Any
    ) -> None: ...
    def read_page(
        self, request: EntityResolutionBatchReadRequestV1
    ) -> EntityResolutionBatchPageV1 | None: ...
    def get_batch(
        self, organization_id: str, batch_id: str
    ) -> EntityResolutionBatchReferenceV1 | None: ...


class ResolutionUnitOfWork(Protocol):
    store: ResolutionStore

    def __enter__(self) -> "ResolutionUnitOfWork": ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> ResolutionUnitOfWork: ...
