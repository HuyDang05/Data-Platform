"""Unit-of-work reference implementation for deterministic tests."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import RLock

from sqlalchemy import text
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.repositories import (
    InMemoryNormalizationStore,
    SqlNormalizationStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    NormalizationContentStore,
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
        self._execution_lock = RLock()

    def __call__(self) -> NormalizationUnitOfWork:
        return InMemoryUnitOfWork(self.store)

    @contextmanager
    def execution_lock(self, organization_id: str, semantic_effect_key: str) -> Iterator[None]:
        del organization_id, semantic_effect_key
        with self._execution_lock:
            yield


class SqlNormalizationUnitOfWork:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        page_content: NormalizationContentStore | None = None,
    ) -> None:
        self._factory = session_factory
        self._page_content = page_content
        self._session: Session | None = None
        self.store: NormalizationStore

    def __enter__(self) -> NormalizationUnitOfWork:
        self._session = self._factory()
        self.store = SqlNormalizationStore(self._session, self._page_content)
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
    def __init__(
        self,
        session_factory: Callable[[], Session],
        page_content: NormalizationContentStore | None = None,
        *,
        lock_session_factory: Callable[[], Session] | None = None,
    ) -> None:
        self._factory = session_factory
        self._page_content = page_content
        # The advisory lock is held for the whole step while the step opens its own units of
        # work. Taking it from the work pool makes every step need two pooled connections at
        # once (hold-and-wait): a pool of one deadlocks and busy pools starve. A dedicated
        # factory keeps the lock connection outside the work pool.
        self._lock_factory = lock_session_factory or session_factory

    def bind_page_content(self, content: NormalizationContentStore) -> None:
        """Store large batch pages in M04 content storage instead of inline rows."""
        self._page_content = content

    def __call__(self) -> NormalizationUnitOfWork:
        return SqlNormalizationUnitOfWork(self._factory, self._page_content)

    @contextmanager
    def execution_lock(self, organization_id: str, semantic_effect_key: str) -> Iterator[None]:
        """Serialize one semantic effect across processes without holding row state open."""

        lock_key = f"m04:{organization_id}:{semantic_effect_key}"
        with self._lock_factory() as session, session.begin():
            # A transaction-scoped advisory lock is safe with Supavisor's
            # transaction pooling and releases automatically on every exit path.
            session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                {"key": lock_key},
            )
            yield


__all__ = [
    "InMemoryUnitOfWork",
    "InMemoryUnitOfWorkFactory",
    "SqlNormalizationUnitOfWork",
    "SqlNormalizationUnitOfWorkFactory",
]
