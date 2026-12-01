"""One SQLAlchemy transaction for every M01 business command."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1_integration.m01_source_registry.infrastructure.db.archive_confirmations import (
    SqlArchiveConfirmationStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.audit_repository import (
    SqlAuditStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.command_receipts import (
    SqlCommandReceiptStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.external_projections import (
    SqlExternalProjectionStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.outbox_repository import (
    SqlOutboxStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.query_repository import (
    SqlSourceQueryRepository,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.source_repository import (
    SqlSourceRepository,
)


class SqlUnitOfWork:
    sources: SqlSourceRepository
    queries: SqlSourceQueryRepository
    receipts: SqlCommandReceiptStore
    audit: SqlAuditStore
    outbox: SqlOutboxStore
    confirmations: SqlArchiveConfirmationStore
    projections: SqlExternalProjectionStore

    def __init__(
        self, session_factory: sessionmaker[Session], *, session: Session | None = None
    ) -> None:
        self._session_factory = session_factory
        self._external_session = session
        self._session: Session | None = None
        self._committed = False

    def __enter__(self) -> SqlUnitOfWork:
        session = self._external_session or self._session_factory()
        self._session = session
        self.sources = SqlSourceRepository(session)
        self.queries = SqlSourceQueryRepository(session)
        self.receipts = SqlCommandReceiptStore(session)
        self.audit = SqlAuditStore(session)
        self.outbox = SqlOutboxStore(session)
        self.confirmations = SqlArchiveConfirmationStore(session)
        self.projections = SqlExternalProjectionStore(session)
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
            if self._external_session is None and (exc_type is not None or not self._committed):
                self._session.rollback()
        finally:
            if self._external_session is None:
                self._session.close()
            self._session = None

    def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        if self._external_session is None:
            self._session.commit()
        else:
            self._session.flush()
        self._committed = True

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
