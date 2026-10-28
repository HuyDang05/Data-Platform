"""Unit-of-work reference implementation for deterministic tests."""

from data_platform.layer2.cleaning_normalization.infrastructure.db.repositories import (
    InMemoryNormalizationStore,
)
from data_platform.layer2.cleaning_normalization.ports import (
    NormalizationStore,
    NormalizationUnitOfWork,
)


class InMemoryUnitOfWork(NormalizationUnitOfWork):
    def __init__(self, store: InMemoryNormalizationStore) -> None:
        self.store: NormalizationStore = store
        self.committed = False

    def __enter__(self) -> NormalizationUnitOfWork:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type is not None:
            self.rollback()

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.committed = False


class InMemoryUnitOfWorkFactory:
    def __init__(self, store: InMemoryNormalizationStore | None = None) -> None:
        self.store = store or InMemoryNormalizationStore()

    def __call__(self) -> NormalizationUnitOfWork:
        return InMemoryUnitOfWork(self.store)


__all__ = ["InMemoryUnitOfWork", "InMemoryUnitOfWorkFactory"]
