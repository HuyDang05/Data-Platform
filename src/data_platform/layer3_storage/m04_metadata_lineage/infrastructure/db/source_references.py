"""SQL store of the source-reference resolution (one short transaction per call)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, cast

from sqlalchemy import CursorResult, select, update
from sqlalchemy.orm import Session, sessionmaker

from .models import SOURCE_REFERENCES

UNRESOLVED = "UNRESOLVED"
#: Safe provenance keys copied into ``safe_values`` (identifiers and kinds only).
_SAFE_KEYS = ("connector", "data_kind", "source_id", "manifest_id", "manifest_version")


class SqlSourceReferenceStore:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self._sessions = sessions

    def unresolved(self, limit: int) -> list[tuple[str, str]]:
        with self._sessions() as session:
            rows = session.execute(
                select(SOURCE_REFERENCES.c.organization_id, SOURCE_REFERENCES.c.source_reference_id)
                .where(SOURCE_REFERENCES.c.provider == UNRESOLVED)
                .order_by(
                    SOURCE_REFERENCES.c.organization_id, SOURCE_REFERENCES.c.source_reference_id
                )
                .limit(limit)
            ).all()
        return [(str(org), str(reference)) for org, reference in rows]

    def mark_resolved(
        self, organization_id: str, resolved: Mapping[str, Mapping[str, str]], now: datetime
    ) -> int:
        updated = 0
        with self._sessions.begin() as session:
            for reference_id, provenance in resolved.items():
                connector = str(provenance.get("connector") or "").strip()
                if not connector:
                    continue  # nothing verifiable: keep it UNRESOLVED
                result = session.execute(
                    update(SOURCE_REFERENCES)
                    .where(
                        SOURCE_REFERENCES.c.organization_id == organization_id,
                        SOURCE_REFERENCES.c.source_reference_id == reference_id,
                        SOURCE_REFERENCES.c.provider == UNRESOLVED,
                    )
                    .values(
                        provider=connector[:32],
                        availability={"provider_identity": "RESOLVED_BY_LAYER1"},
                        safe_values={
                            key: str(provenance[key]) for key in _SAFE_KEYS if key in provenance
                        },
                        verified_at=now,
                    )
                )
                updated += int(cast(CursorResult[Any], result).rowcount or 0)
        return updated


__all__ = ["UNRESOLVED", "SqlSourceReferenceStore"]
