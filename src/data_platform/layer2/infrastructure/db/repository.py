"""SQLAlchemy intake persistence including queued run writes."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer2.domain.run_states import InboxStatus
from data_platform.layer2.infrastructure.db.models import (
    InboxEventModel,
    Layer2OutboxCommandModel,
    ProcessingRunModel,
    StepRunModel,
    WorkflowSnapshotModel,
)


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
        return None if row is None else _run_mapping(row)

    def get_run_by_plan(
        self, tenant_id: str, plan_id: UUID, version: int
    ) -> dict[str, object] | None:
        row = self.session.scalar(
            select(ProcessingRunModel).where(
                ProcessingRunModel.tenant_id == tenant_id,
                ProcessingRunModel.processing_plan_id == plan_id,
                ProcessingRunModel.processing_plan_version == version,
            )
        )
        return None if row is None else _run_mapping(row)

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
            "payload_sha256": row.payload_sha256,
        }

    def persist_queued_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> None:
        self.session.add(
            ProcessingRunModel(
                run_id=run["run_id"],
                tenant_id=run["tenant_id"],
                origin_event_id=run["origin_event_id"],
                processing_plan_id=run["processing_plan_id"],
                processing_plan_version=run["processing_plan_version"],
                plan_fingerprint=run["plan_fingerprint"],
                asset_id=run["asset_id"],
                asset_version=run["asset_version"],
                asset_type=run["asset_type"],
                source_id=run["source_id"],
                source_type=run["source_type"],
                route=run["route"],
                status=run["status"],
                correlation_id=run["correlation_id"],
                workflow_snapshot_id=run["workflow_snapshot_id"],
                error_code=run["error_code"],
                created_at=run["created_at"],
                updated_at=run["updated_at"],
            )
        )
        self.session.add(
            WorkflowSnapshotModel(
                snapshot_id=snapshot["snapshot_id"],
                tenant_id=snapshot["tenant_id"],
                run_id=snapshot["run_id"],
                origin_event_id=snapshot["origin_event_id"],
                processing_plan_id=snapshot["processing_plan_id"],
                processing_plan_version=snapshot["processing_plan_version"],
                plan_fingerprint=snapshot["plan_fingerprint"],
                asset_id=snapshot["asset_id"],
                asset_version=snapshot["asset_version"],
                asset_type=snapshot["asset_type"],
                route=snapshot["route"],
                recommended_processors=snapshot["recommended_processors"],
                workflow_definition_version=snapshot["workflow_definition_version"],
                policy_version=snapshot["policy_version"],
                correlation_id=snapshot["correlation_id"],
                raw_reference=snapshot["raw_reference"],
                created_at=snapshot["created_at"],
            )
        )
        if step is not None:
            self.session.add(
                StepRunModel(
                    step_id=step["step_id"],
                    tenant_id=step["tenant_id"],
                    run_id=step["run_id"],
                    step_key=step["step_key"],
                    status=step["status"],
                    created_at=step["created_at"],
                )
            )
        self.session.add(
            Layer2OutboxCommandModel(
                command_id=outbox["command_id"],
                tenant_id=outbox["tenant_id"],
                run_id=outbox["run_id"],
                command_type=outbox["command_type"],
                payload=dict(outbox["payload"]),
                state=outbox["state"],
                correlation_id=outbox["correlation_id"],
                created_at=outbox["created_at"],
            )
        )
        inbox = self.session.scalar(
            select(InboxEventModel).where(
                InboxEventModel.tenant_id == run["tenant_id"],
                InboxEventModel.event_id == inbox_event_id,
            )
        )
        if inbox is not None:
            inbox.status = InboxStatus.ACCEPTED.value
            inbox.run_id = run["run_id"]
            inbox.updated_at = datetime.now(tz=UTC)


def _run_mapping(row: ProcessingRunModel) -> dict[str, object]:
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
        "workflow_snapshot_id": row.workflow_snapshot_id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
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
