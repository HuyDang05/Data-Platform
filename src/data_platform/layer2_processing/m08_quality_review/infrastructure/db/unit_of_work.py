"""Short transaction UoWs for production SQLAlchemy and deterministic local composition."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import Table, func, select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.messaging_repositories import (
    InMemoryMessagingRepository,
    SqlMessagingRepository,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.publication_repositories import (
    InMemoryPublicationRepository,
    SqlPublicationRepository,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.quality_review_repositories import (
    InMemoryQualityReviewRepository,
    SqlQualityReviewRepository,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.records import (
    InMemoryRecordRepository,
    SqlRecordRepository,
)


class InMemoryUnitOfWork:
    def __init__(self) -> None:
        self.quality_review = InMemoryQualityReviewRepository()
        self.publication = InMemoryPublicationRepository()
        self.messaging = InMemoryMessagingRepository()
        self.records = InMemoryRecordRepository()
        self.committed = False

    def __enter__(self) -> "InMemoryUnitOfWork":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def commit(self) -> None:
        self.committed = True

    def db_now(self) -> datetime:
        return datetime.now(UTC)


class SqlAlchemyUnitOfWork:
    """Own one short transaction and expose DB time plus tenant-scoped CAS primitives."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory
        self.session: Session | None = None
        self.quality_review: SqlQualityReviewRepository
        self.publication: SqlPublicationRepository
        self.messaging: SqlMessagingRepository
        self.records: SqlRecordRepository
        self.committed = False

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self._session_factory()
        self.session.begin()
        self.quality_review = SqlQualityReviewRepository(self.session)
        self.publication = SqlPublicationRepository(self.session)
        self.messaging = SqlMessagingRepository(self.session)
        self.records = SqlRecordRepository(self.session)
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self.session is None:
            return
        if exc_type is not None or not self.committed:
            self.session.rollback()
        self.session.close()

    def db_now(self) -> datetime:
        if self.session is None:
            raise RuntimeError("unit of work is not active")
        value = self.session.execute(select(func.now())).scalar_one()
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value

    def commit(self) -> None:
        if self.session is None:
            raise RuntimeError("unit of work is not active")
        self.session.commit()
        self.committed = True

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
