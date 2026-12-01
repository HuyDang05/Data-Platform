"""One-time archive confirmation persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.application.models import (
    ArchiveConfirmationRecord,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    ArchiveConfirmationRow,
)


class SqlArchiveConfirmationStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, record: ArchiveConfirmationRecord) -> None:
        self._session.add(
            ArchiveConfirmationRow(
                confirmation_id=record.confirmation_id,
                organization_id=record.organization_id,
                source_id=record.source_id,
                token_digest=record.token_digest,
                expires_at=record.expires_at,
                issued_by=record.issued_by,
                consumed_at=record.consumed_at,
                consumed_by=record.consumed_by,
            )
        )

    def consume(
        self,
        organization_id: str,
        source_id: UUID,
        token_digest: str,
        principal_id: str,
    ) -> ArchiveConfirmationRecord | None:
        row = self._session.execute(
            select(ArchiveConfirmationRow)
            .where(
                ArchiveConfirmationRow.organization_id == organization_id,
                ArchiveConfirmationRow.source_id == source_id,
                ArchiveConfirmationRow.token_digest == token_digest,
                ArchiveConfirmationRow.consumed_at.is_(None),
            )
            .with_for_update()
        ).scalar_one_or_none()
        if row is None:
            return None
        row.consumed_at = datetime.now(UTC)
        row.consumed_by = principal_id
        return ArchiveConfirmationRecord(
            row.confirmation_id,
            row.organization_id,
            row.source_id,
            row.token_digest,
            row.expires_at,
            row.issued_by,
            row.consumed_at,
            row.consumed_by,
        )
