"""Atomic SQLAlchemy unit of work for M03 state transitions."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from .repositories import SqlExtractionStore


class SqlExtractionUnitOfWork:
    def __init__(self, factory: Callable[[], Session]) -> None:
        self._factory = factory
        self._session: Session | None = None
        self.store: SqlExtractionStore

    def __enter__(self) -> SqlExtractionUnitOfWork:
        self._session = self._factory()
        self.store = SqlExtractionStore(self._session)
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
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        self._session.rollback()


__all__ = ["SqlExtractionUnitOfWork"]
