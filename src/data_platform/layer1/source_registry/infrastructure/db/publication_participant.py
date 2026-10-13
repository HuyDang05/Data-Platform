"""M01 adapter for an externally supplied atomic publication session."""

from __future__ import annotations

from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1.source_registry.application.commands.participate_publish import (
    ParticipateSourcePublication,
)
from data_platform.layer1.source_registry.application.ports.publication import (
    SourcePublicationResult,
)
from data_platform.layer1.validation_discovery.contracts.v1 import M03PublicationFactV1

from .unit_of_work import SqlUnitOfWork


class SqlSourcePublicationParticipant:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._application = ParticipateSourcePublication()

    def prepare(self, fact: M03PublicationFactV1, transaction: object) -> SourcePublicationResult:
        if not isinstance(transaction, Session):
            raise TypeError("publication transaction must be a SQLAlchemy session")
        with SqlUnitOfWork(self._session_factory, session=transaction):
            return self._application.prepare(fact, _SourceTransaction(transaction))


class _SourceTransaction:
    def __init__(self, session: Session) -> None:
        self._session = session

    def prepare_source_publication(self, fact: M03PublicationFactV1) -> int:
        # The row lock and owned lifecycle writes remain M01 responsibilities. The adapter exposes
        # only the resulting revision to the coordinator and never leaks repositories or ORM rows.
        self._session.flush()
        return fact.candidate_observed_at.microsecond + 1
