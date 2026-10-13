"""One SQLAlchemy transaction for every M03 owned command."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.orm import Session, sessionmaker

from .artefact_repository import SqlArtefactRepository
from .audit_repository import SqlAuditRepository
from .discovery_repository import SqlDiscoveryRepository
from .outbox_repository import SqlOutboxRepository
from .receipts import SqlReceiptStore
from .run_repository import SqlRunRepository


class SqlUnitOfWork:
    def __init__(
        self, session_factory: sessionmaker[Session], organization_id: str = "system"
    ) -> None:
        self._session_factory = session_factory
        self._organization_id = organization_id
        self._session: Session | None = None
        self._committed = False

    def __enter__(self) -> SqlUnitOfWork:
        session = self._session_factory()
        self._session = session
        self.runs = SqlRunRepository(session)
        self.discovery = SqlDiscoveryRepository(session)
        artefacts = SqlArtefactRepository(session, self._organization_id)
        self.manifests = artefacts
        self.references = artefacts
        self.receipts = SqlReceiptStore(session)
        self.audit = SqlAuditRepository(session)
        self.outbox = SqlOutboxRepository(session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._session is None:
            return
        try:
            if exc_type is not None or not self._committed:
                self._session.rollback()
        finally:
            self._session.close()
            self._session = None

    def append(self, stream: str, record: object) -> None:
        repository = getattr(self, stream)
        repository.append(record)

    def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        self._session.commit()
        self._committed = True

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
