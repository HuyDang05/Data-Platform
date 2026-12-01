"""Transactional page replay and checkpoint persistence."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...domain.errors import CorruptReplay
from .models import DiscoveryCheckpointRow, DiscoveryPageReceiptRow


class SqlDiscoveryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def accept_page(
        self,
        *,
        receipt_id: UUID,
        run_id: UUID,
        page_id: str,
        sequence: int,
        fingerprint: str,
        item_count: int,
        byte_size: int,
        coverage_delta: dict[str, object],
        accepted_at: datetime,
    ) -> bool:
        existing = self._session.scalar(
            select(DiscoveryPageReceiptRow)
            .where(
                DiscoveryPageReceiptRow.run_id == run_id,
                DiscoveryPageReceiptRow.page_id == page_id,
            )
            .with_for_update()
        )
        if existing:
            if existing.fingerprint != fingerprint:
                raise CorruptReplay("page replay changed content")
            return False
        self._session.add(
            DiscoveryPageReceiptRow(
                receipt_id=receipt_id,
                run_id=run_id,
                page_id=page_id,
                sequence=sequence,
                fingerprint=fingerprint,
                item_count=item_count,
                byte_size=byte_size,
                coverage_delta=coverage_delta,
                accepted_at=accepted_at,
            )
        )
        return True

    def checkpoint(self, row: DiscoveryCheckpointRow) -> None:
        self._session.merge(row)
