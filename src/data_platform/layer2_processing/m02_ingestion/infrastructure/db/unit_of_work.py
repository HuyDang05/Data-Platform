"""M02 in-memory and SQL unit-of-work implementations."""

from __future__ import annotations

import copy
from types import TracebackType
from typing import cast

from sqlalchemy.orm import Session

from data_platform.layer2_processing.m02_ingestion.ports.persistence import (
    IngestionUnitOfWork,
)

from .repositories import InMemoryIngestionStore, SqlIngestionStore


class InMemoryIngestionUnitOfWork:
    def __init__(self, store: InMemoryIngestionStore) -> None:
        self.store = store
        self._snapshot: dict[str, object] | None = None
        self._committed = False

    def __enter__(self) -> InMemoryIngestionUnitOfWork:
        self.store.lock.acquire()
        self._snapshot = {
            name: copy.deepcopy(value) for name, value in vars(self.store).items() if name != "lock"
        }
        self._committed = False
        return self

    def commit(self) -> None:
        self._committed = True

    def rollback(self) -> None:
        if self._snapshot is not None:
            for name, value in self._snapshot.items():
                setattr(self.store, name, value)

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if exc_type is not None or not self._committed:
                self.rollback()
        finally:
            self.store.lock.release()


class InMemoryUnitOfWorkFactory:
    def __init__(self, store: InMemoryIngestionStore | None = None) -> None:
        self.store = store or InMemoryIngestionStore()

    def __call__(self) -> IngestionUnitOfWork:
        return cast(IngestionUnitOfWork, InMemoryIngestionUnitOfWork(self.store))


class SqlIngestionUnitOfWork:
    def __init__(self, session: Session) -> None:
        self._session = session
        self.store = SqlIngestionStore(session)

    def __enter__(self) -> SqlIngestionUnitOfWork:
        return self

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.rollback()
        self._session.close()


__all__ = ["InMemoryIngestionUnitOfWork", "InMemoryUnitOfWorkFactory", "SqlIngestionUnitOfWork"]
