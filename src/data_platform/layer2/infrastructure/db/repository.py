"""SQLAlchemy stubs for Layer 2 intake persistence."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer2.domain.run_states import InboxStatus
from data_platform.layer2.infrastructure.db.models import InboxEventModel, ProcessingRunModel


class SqlIntakeUnitOfWork:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        event_type: str,
        schema_version: str,
        payload_sha256: str,
        correlation_id: UUID,
        processing_plan_id: UUID | None,
        processing_plan_version: int | None,
        status: InboxStatus,
    ) -> UUID:
        existing = self.get_inbox(tenant_id, event_id)
        if existing is not None:
            return UUID(str(existing["inbox_id"]))
        now = datetime.now(tz=UTC)
        inbox_id = uuid4()
        self.session.add(
            InboxEventModel(
                inbox_id=inbox_id,
                tenant_id=tenant_id,
                event_id=event_id,
                event_type=event_type,
                schema_version=schema_version,
                payload_sha256=payload_sha256,
                correlation_id=correlation_id,
                processing_plan_id=processing_plan_id,
                processing_plan_version=processing_plan_version,
                status=status.value,
                run_id=None,
                error_code=None,
                attempt_count=0,
                received_at=now,
                updated_at=now,
            )
        )
        return inbox_id

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self.session.scalar(
            select(ProcessingRunModel).where(
                ProcessingRunModel.tenant_id == tenant_id,
                ProcessingRunModel.run_id == run_id,
            )
        )
        if row is None:
            return None
        return {
            "run_id": row.run_id,
            "tenant_id": row.tenant_id,
            "status": row.status,
            "processing_plan_id": row.processing_plan_id,
            "processing_plan_version": row.processing_plan_version,
            "asset_id": row.asset_id,
            "asset_version": row.asset_version,
            "asset_type": row.asset_type,
            "route": row.route,
            "origin_event_id": row.origin_event_id,
            "plan_fingerprint": row.plan_fingerprint,
            "error_code": row.error_code,
            "correlation_id": row.correlation_id,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    def get_inbox(self, tenant_id: str, event_id: UUID) -> dict[str, object] | None:
        row = self.session.scalar(
            select(InboxEventModel).where(
                InboxEventModel.tenant_id == tenant_id,
                InboxEventModel.event_id == event_id,
            )
        )
        if row is None:
            return None
        return {
            "inbox_id": row.inbox_id,
            "tenant_id": row.tenant_id,
            "event_id": row.event_id,
            "status": row.status,
            "run_id": row.run_id,
            "error_code": row.error_code,
        }


class SqlIntakeStore:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @contextmanager
    def transaction(self) -> Iterator[SqlIntakeUnitOfWork]:
        session = self._session_factory()
        try:
            yield SqlIntakeUnitOfWork(session)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
