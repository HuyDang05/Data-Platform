"""PostgreSQL durable store for validation/discovery orchestration."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ...application.durable_workflow import DurableRunStore
from ...domain.runs import RunAggregate
from .mappers import row_to_run, run_to_row
from .models import CommandReceiptRow, DiscoveryRunRow, ValidationRunRow


class SqlDurableRunStore(DurableRunStore):
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def create(self, kind: str, run: RunAggregate, idempotency_key: str) -> UUID:
        command = f"REQUEST_{kind.upper()}"
        request_hash = hashlib.sha256(
            f"{kind}:{run.snapshot.source_id}:{run.snapshot.config_version_id}".encode()
        ).hexdigest()
        with self._sessions.begin() as session:
            receipt = session.scalar(
                select(CommandReceiptRow).where(
                    CommandReceiptRow.organization_id == run.snapshot.organization_id,
                    CommandReceiptRow.command_kind == command,
                    CommandReceiptRow.key == idempotency_key,
                )
            )
            if receipt is not None:
                if receipt.request_hash != request_hash:
                    raise ValueError("idempotency key was reused with different content")
                return UUID(str(receipt.result["run_id"]))
            row = run_to_row(run)
            if kind == "validation":
                session.add(row)
            elif kind == "discovery":
                validation_id = session.scalar(
                    select(ValidationRunRow.run_id)
                    .where(
                        ValidationRunRow.config_version_id == run.snapshot.config_version_id,
                        ValidationRunRow.state == "SUCCEEDED",
                    )
                    .order_by(ValidationRunRow.completed_at.desc())
                    .limit(1)
                )
                if validation_id is None:
                    raise ValueError("discovery requires a successful validation")
                values = {
                    column.name: getattr(row, column.name)
                    for column in ValidationRunRow.__table__.columns
                }
                session.add(DiscoveryRunRow(**values, validation_run_id=validation_id))
            else:
                raise ValueError("unknown run kind")
            session.add(
                CommandReceiptRow(
                    receipt_id=uuid4(),
                    organization_id=run.snapshot.organization_id,
                    command_kind=command,
                    key=idempotency_key,
                    request_hash=request_hash,
                    result={"run_id": str(run.run_id)},
                    created_at=run.snapshot.queued_at,
                    expires_at=run.snapshot.queued_at + timedelta(hours=24),
                )
            )
        return run.run_id

    def get(self, kind: str, run_id: UUID) -> RunAggregate | None:
        with self._sessions() as session:
            row = session.get(self._row_type(kind), run_id)
            return (
                row_to_run(cast(ValidationRunRow | DiscoveryRunRow, row))
                if row is not None
                else None
            )

    def save(self, kind: str, run: RunAggregate) -> None:
        with self._sessions.begin() as session:
            row = session.get(self._row_type(kind), run.run_id, with_for_update=True)
            if row is None:
                raise LookupError(f"{kind} run was not found")
            incoming = run_to_row(run)
            for field in (
                "state",
                "attempt",
                "lease_owner",
                "lease_expires_at",
                "completed_at",
                "terminal_code",
            ):
                setattr(row, field, getattr(incoming, field))

    @staticmethod
    def _row_type(kind: str) -> type[ValidationRunRow] | type[DiscoveryRunRow]:
        if kind == "validation":
            return ValidationRunRow
        if kind == "discovery":
            return DiscoveryRunRow
        raise ValueError("unknown run kind")
