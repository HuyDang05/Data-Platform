"""Unit-of-work reference implementation for deterministic tests."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from data_platform.layer2.cleaning_normalization.infrastructure.db.repositories import (
    InMemoryNormalizationStore,
    SqlNormalizationStore,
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


class SqlNormalizationUnitOfWork:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory
        self._session: Session | None = None
        self.store: NormalizationStore

    def __enter__(self) -> NormalizationUnitOfWork:
        self._session = self._factory()
        self.store = SqlNormalizationStore(self._session)
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self._session is None:
            return
        if exc_type is not None:
            self._session.rollback()
        self._session.close()

    def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        self._session.commit()

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()


class SqlNormalizationUnitOfWorkFactory:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory

    def __call__(self) -> NormalizationUnitOfWork:
        return SqlNormalizationUnitOfWork(self._factory)


__all__ = [
    "InMemoryUnitOfWork",
    "InMemoryUnitOfWorkFactory",
    "SqlNormalizationUnitOfWork",
    "SqlNormalizationUnitOfWorkFactory",
]
