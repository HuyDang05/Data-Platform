"""Short-lived SQL and deterministic in-memory M06 units of work."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    SemanticStore,
    SemanticUnitOfWork,
)

from .repositories import InMemorySemanticStore, SqlSemanticStore


class InMemorySemanticUnitOfWork:
    def __init__(self, store: InMemorySemanticStore) -> None:
        self.store, self.committed = store, False

    def __enter__(self) -> "InMemorySemanticUnitOfWork":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type is not None:
            self.committed = False

    def commit(self) -> None:
        self.committed = True


class InMemorySemanticUnitOfWorkFactory:
    def __init__(self, store: InMemorySemanticStore | None = None) -> None:
        self.store = store or InMemorySemanticStore()

    def __call__(self) -> InMemorySemanticUnitOfWork:
        return InMemorySemanticUnitOfWork(self.store)


class SqlSemanticUnitOfWork:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory
        self._session: Session | None = None
        self.store: SemanticStore

    def __enter__(self) -> SemanticUnitOfWork:
        self._session = self._factory()
        self.store = SqlSemanticStore(self._session)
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


class SqlSemanticUnitOfWorkFactory:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory

    def __call__(self) -> SemanticUnitOfWork:
        return SqlSemanticUnitOfWork(self._factory)


__all__ = [
    "InMemorySemanticUnitOfWorkFactory",
    "SqlSemanticUnitOfWorkFactory",
]
