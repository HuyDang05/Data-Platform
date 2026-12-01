"""M06 persistence and transaction protocols."""

from collections.abc import Sequence
from typing import Any, Protocol

from data_platform.layer2_processing.m06_semantic_enrichment.domain.artifacts import (
    SemanticArtifact,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.sessions import (
    SemanticSession,
    WorkUnit,
)


class SemanticStore(Protocol):
    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None: ...
    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None: ...
    def upsert(self, collection: str, organization_id: str, object_id: str, value: Any) -> None: ...
    def list_collection(
        self, collection: str, organization_id: str, *, limit: int = 500
    ) -> tuple[Any, ...]: ...
    def compare_and_swap_head(
        self,
        organization_id: str,
        logical_id: str,
        expected_artifact_id: str,
        artifact: SemanticArtifact,
    ) -> None: ...
    def get_many(
        self, collection: str, organization_id: str, object_ids: Sequence[str]
    ) -> dict[str, Any]: ...
    def append_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None: ...
    def upsert_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None: ...
    def count_collection(self, collection: str, organization_id: str) -> int: ...
    def get_session(self, organization_id: str, session_id: str) -> SemanticSession | None: ...
    def list_work(self, organization_id: str, session_id: str) -> tuple[WorkUnit, ...]: ...


class SemanticUnitOfWork(Protocol):
    store: SemanticStore

    def __enter__(self) -> "SemanticUnitOfWork": ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> SemanticUnitOfWork: ...


__all__ = ["SemanticStore", "SemanticUnitOfWork", "UnitOfWorkFactory"]
