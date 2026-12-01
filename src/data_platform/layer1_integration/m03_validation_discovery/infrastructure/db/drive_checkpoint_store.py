"""M03-owned persistence for credential-free Google Drive traversal checkpoints."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1_integration.m02_connector_adapters.domain.drive_traversal import (
    DriveTraversalCheckpointV1,
)

from .models import DiscoveryCheckpointRow


class SqlDriveCheckpointStore:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def load(self, run_id: UUID) -> tuple[DriveTraversalCheckpointV1, list[dict[str, Any]]] | None:
        with self._sessions() as session:
            row = session.get(DiscoveryCheckpointRow, run_id)
            if row is None:
                return None
            payload = row.coverage
            checkpoint = DriveTraversalCheckpointV1.from_dict(
                dict(payload.get("drive_checkpoint") or {})
            )
            items = [dict(item) for item in payload.get("items", []) if isinstance(item, dict)]
            return checkpoint, items

    def save(
        self,
        run_id: UUID,
        checkpoint: DriveTraversalCheckpointV1,
        items: list[dict[str, Any]],
        now: datetime,
    ) -> None:
        checkpoint_payload = checkpoint.to_dict()
        canonical = json.dumps(checkpoint_payload, sort_keys=True, separators=(",", ":"))
        with self._sessions.begin() as session:
            row = session.get(DiscoveryCheckpointRow, run_id, with_for_update=True)
            values = {
                "sequence": checkpoint.processed_pages,
                "cursor": checkpoint.current_page_token,
                "cursor_checksum": hashlib.sha256(canonical.encode()).hexdigest(),
                "coverage": {"drive_checkpoint": checkpoint_payload, "items": items},
                "accepted_pages": checkpoint.processed_pages,
                "accepted_items": checkpoint.processed_items,
                "accepted_bytes": checkpoint.processed_bytes,
                "updated_at": now,
            }
            if row is None:
                session.add(DiscoveryCheckpointRow(run_id=run_id, **values))
            else:
                for key, value in values.items():
                    setattr(row, key, value)


__all__ = ["SqlDriveCheckpointStore"]
