"""Short transaction M07 units of work with fence-aware commit."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

from sqlalchemy.orm import Session

from . import models
from .repositories import InMemoryRepository, SqlRepository

_REPOSITORIES = {
    "sessions": models.SESSIONS,
    "chunk_sets": models.CHUNK_SETS,
    "chunks": models.CHUNKS,
    "citations": models.CITATIONS,
    "links": models.LINKS,
    "exclusions": models.EXCLUSIONS,
    "jobs": models.EMBEDDING_JOBS,
    "descriptors": models.DESCRIPTORS,
    "shards": models.VECTOR_SHARDS,
    "cache": models.CACHE_ENTRIES,
    "checkpoints": models.CHECKPOINTS,
    "inbox": models.COMMAND_INBOX,
    "effects": models.EFFECTS,
    "outbox": models.OUTBOX,
}


class InMemoryM07UnitOfWork:
    def __init__(self, repositories: SimpleNamespace | None = None) -> None:
        self._repositories = repositories or SimpleNamespace(
            **{name: InMemoryRepository() for name in _REPOSITORIES}
        )
        self.committed_fence: int | None = None
        for name in _REPOSITORIES:
            setattr(self, name, getattr(self._repositories, name))

    def __enter__(self) -> InMemoryM07UnitOfWork:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type is not None:
            self.rollback()

    def commit(self, fence: int) -> None:
        if fence < 1:
            raise ValueError("fence must be positive")
        self.committed_fence = fence

    def rollback(self) -> None:
        self.committed_fence = None


class SqlM07UnitOfWork:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._factory = session_factory
        self._session: Session | None = None
        self.committed = False

    def __enter__(self) -> SqlM07UnitOfWork:
        session = self._factory()
        self._session = session
        for name, table in _REPOSITORIES.items():
            setattr(self, name, SqlRepository(session, table))
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self._session is None:
            return
        if exc_type is not None or not self.committed:
            self._session.rollback()
        self._session.close()

    def commit(self, fence: int) -> None:
        if self._session is None or fence < 1:
            raise RuntimeError("inactive unit of work or invalid fence")
        self._session.commit()
        self.committed = True

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()


__all__ = ["InMemoryM07UnitOfWork", "SqlM07UnitOfWork"]
