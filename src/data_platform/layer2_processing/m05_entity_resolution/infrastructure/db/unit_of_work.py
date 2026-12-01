from collections.abc import Callable

from sqlalchemy.orm import Session

from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
    SqlResolutionStore,
)
from data_platform.layer2_processing.m05_entity_resolution.ports import (
    ResolutionStore,
    ResolutionUnitOfWork,
)


class InMemoryResolutionUnitOfWork:
    def __init__(self, store: InMemoryResolutionStore) -> None:
        self.store, self.committed = store, False

    def __enter__(self) -> "InMemoryResolutionUnitOfWork":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type:
            self.committed = False

    def commit(self) -> None:
        self.committed = True


class InMemoryResolutionUnitOfWorkFactory:
    def __init__(self, store: InMemoryResolutionStore | None = None) -> None:
        self.store = store or InMemoryResolutionStore()

    def __call__(self) -> InMemoryResolutionUnitOfWork:
        return InMemoryResolutionUnitOfWork(self.store)


class SqlResolutionUnitOfWork:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory
        self._session: Session | None = None
        self.store: ResolutionStore

    def __enter__(self) -> ResolutionUnitOfWork:
        self._session = self._factory()
        self.store = SqlResolutionStore(self._session)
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


class SqlResolutionUnitOfWorkFactory:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory

    def __call__(self) -> ResolutionUnitOfWork:
        return SqlResolutionUnitOfWork(self._factory)


__all__ = [
    "InMemoryResolutionUnitOfWork",
    "InMemoryResolutionUnitOfWorkFactory",
    "SqlResolutionUnitOfWork",
    "SqlResolutionUnitOfWorkFactory",
]
