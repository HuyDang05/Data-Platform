"""Unit-of-work implementations for local checkpoints and SQL composition."""

from __future__ import annotations

from collections.abc import Callable
from types import TracebackType
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from .repositories import InMemoryWorkflowStore


class InMemoryUnitOfWork:
    def __init__(self, store: InMemoryWorkflowStore) -> None:
        self.store = store
        self._committed = False
        self._backup: tuple[Any, ...] | None = None

    def __enter__(self) -> InMemoryUnitOfWork:
        self.store.lock.acquire()
        self._committed = False
        self._backup = (
            self.store.inbox.copy(),
            self.store.originals.copy(),
            self.store.runs.copy(),
            self.store.snapshots.copy(),
            self.store.steps.copy(),
            self.store.controls.copy(),
            self.store.deliveries.copy(),
            self.store.effects.copy(),
            self.store.decisions.copy(),
            self.store.checkpoints.copy(),
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if (exc_type is not None or not self._committed) and self._backup is not None:
            (
                self.store.inbox,
                self.store.originals,
                self.store.runs,
                self.store.snapshots,
                self.store.steps,
                self.store.controls,
                self.store.deliveries,
                self.store.effects,
                self.store.decisions,
                self.store.checkpoints,
            ) = self._backup
        self.store.lock.release()

    def commit(self) -> None:
        self._committed = True

    def rollback(self) -> None:
        self._committed = False


class SqlUnitOfWork:
    def __init__(
        self, session_factory: sessionmaker[Session], store_factory: Callable[[Session], Any]
    ) -> None:
        self._session_factory = session_factory
        self._store_factory = store_factory
        self._session: Session | None = None
        self.store: Any = None

    def __enter__(self) -> SqlUnitOfWork:
        self._session = self._session_factory()
        self.store = self._store_factory(self._session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._session is not None:
            if exc_type is not None:
                self._session.rollback()
            self._session.close()
            self._session = None

    def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        self._session.commit()

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()


__all__ = ["InMemoryUnitOfWork", "SqlUnitOfWork"]
