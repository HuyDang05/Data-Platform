"""Short transaction UoWs for production SQLAlchemy and deterministic local composition."""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy import Table, func, select, update
from sqlalchemy.orm import Session

from data_platform.layer2.quality_review.domain.errors import ConflictError
from data_platform.layer2.quality_review.infrastructure.db.publication_repositories import (
    InMemoryPublicationRepository,
)
from data_platform.layer2.quality_review.infrastructure.db.quality_review_repositories import (
    InMemoryQualityReviewRepository,
)


class InMemoryUnitOfWork:
    def __init__(self) -> None:
        self.quality_review = InMemoryQualityReviewRepository()
        self.publication = InMemoryPublicationRepository()
        self.committed = False

    def __enter__(self) -> "InMemoryUnitOfWork":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def commit(self) -> None:
        self.committed = True


class SqlAlchemyUnitOfWork:
    """Own one short transaction and expose DB time plus tenant-scoped CAS primitives."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory
        self.session: Session | None = None

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self._session_factory()
        self.session.begin()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self.session is None:
            return
        if exc_type is None:
            self.session.commit()
        else:
            self.session.rollback()
        self.session.close()

    def db_now(self) -> datetime:
        if self.session is None:
            raise RuntimeError("unit of work is not active")
        return self.session.execute(select(func.now())).scalar_one()

    def cas_revision(
        self,
        table: Table,
        organization_id: str,
        identity: str,
        expected_revision: int,
        values: dict[str, object],
    ) -> None:
        if self.session is None:
            raise RuntimeError("unit of work is not active")
        statement = (
            update(table)
            .where(
                table.c.organization_id == organization_id,
                table.c.identity == identity,
                table.c.revision == expected_revision,
            )
            .values(**values, revision=expected_revision + 1)
        )
        result = self.session.execute(statement)
        if getattr(result, "rowcount", 0) != 1:
            raise ConflictError("compare-and-swap conflict")


__all__ = ["InMemoryUnitOfWork", "SqlAlchemyUnitOfWork"]
