"""Conditional run persistence and lease-safe transitions."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...domain.runs import RunAggregate
from .mappers import row_to_run, run_to_row
from .models import ValidationRunRow


class SqlRunRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, run_id: UUID) -> RunAggregate | None:
        row = self._session.get(ValidationRunRow, run_id)
        return row_to_run(row) if row else None

    def active_for_config(self, config_version_id: UUID) -> RunAggregate | None:
        row = self._session.scalar(
            select(ValidationRunRow)
            .where(
                ValidationRunRow.config_version_id == config_version_id,
                ValidationRunRow.state.in_(("QUEUED", "RUNNING")),
            )
            .with_for_update(skip_locked=True)
        )
        return row_to_run(row) if row else None

    def add(self, run: RunAggregate) -> None:
        self._session.add(run_to_row(run))

    def save(self, run: RunAggregate) -> None:
        row = self._session.get(ValidationRunRow, run.run_id, with_for_update=True)
        if row is None:
            self.add(run)
            return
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
