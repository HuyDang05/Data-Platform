"""Owner-local JSON records over the generic ``m08_*`` envelope tables."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from .codec import JsonRecord, decode, encode
from .models import (
    AUDIT_LOG,
    EVALUATION_SESSIONS,
    MANIFESTS,
    OUTBOX,
    QUALITY_REPORTS,
    REVIEW_REQUIREMENTS,
    RULE_BUNDLES,
    RULE_RESULTS,
)

_TABLES: dict[str, Any] = {
    "audit_log": AUDIT_LOG,
    "evaluation_sessions": EVALUATION_SESSIONS,
    "manifests": MANIFESTS,
    "outbox": OUTBOX,
    "quality_reports": QUALITY_REPORTS,
    "review_requirements": REVIEW_REQUIREMENTS,
    "rule_bundles": RULE_BUNDLES,
    "rule_results": RULE_RESULTS,
    # The M05 objects a current published manifest carries (one record per
    # scope, identity ``published-objects:<scope>``) - read by other runs for
    # their cross-source references.  Shares the rule-result envelope table.
    "published_objects": RULE_RESULTS,
    # Live progress of a running quality step (one record per run, identity
    # ``progress:<run_id>``, aggregate ``progress``).
    "progress": EVALUATION_SESSIONS,
}


def _table(collection: str) -> Any:
    if collection not in _TABLES:
        raise ValueError(f"unknown M08 record collection: {collection}")
    return _TABLES[collection]


class InMemoryRecordRepository:
    def __init__(self) -> None:
        self.rows: dict[str, dict[tuple[str, str], tuple[str | None, JsonRecord]]] = defaultdict(
            dict
        )

    def get(self, collection: str, organization_id: str, identity: str) -> JsonRecord | None:
        _table(collection)
        found = self.rows[collection].get((organization_id, identity))
        return None if found is None else found[1]

    def put(
        self,
        collection: str,
        organization_id: str,
        identity: str,
        record: JsonRecord,
        *,
        aggregate_id: str | None = None,
    ) -> None:
        _table(collection)
        self.rows[collection][(organization_id, identity)] = (aggregate_id, record)

    def list(
        self,
        collection: str,
        organization_id: str,
        *,
        aggregate_id: str | None = None,
        state: str | None = None,
        limit: int = 10_000,
    ) -> list[tuple[str, JsonRecord]]:
        _table(collection)
        rows = sorted(
            (identity, record)
            for (owner, identity), (aggregate, record) in self.rows[collection].items()
            if owner == organization_id
            and (aggregate_id is None or aggregate == aggregate_id)
            and (state is None or record.state == state)
        )
        return rows[:limit]


class SqlRecordRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, collection: str, organization_id: str, identity: str) -> JsonRecord | None:
        table = _table(collection)
        payload = self._session.execute(
            select(table.c.safe_payload).where(
                table.c.organization_id == organization_id, table.c.identity == identity
            )
        ).scalar_one_or_none()
        if payload is None:
            return None
        value = decode(payload)
        return value if isinstance(value, JsonRecord) else None

    def put(
        self,
        collection: str,
        organization_id: str,
        identity: str,
        record: JsonRecord,
        *,
        aggregate_id: str | None = None,
    ) -> None:
        table = _table(collection)
        payload = encode(record)
        checksum = sha256(payload).hexdigest()
        exists = self._session.execute(
            select(table.c.identity).where(
                table.c.organization_id == organization_id, table.c.identity == identity
            )
        ).scalar_one_or_none()
        if exists is None:
            self._session.execute(
                insert(table).values(
                    organization_id=organization_id,
                    identity=identity,
                    aggregate_id=aggregate_id,
                    state=record.state,
                    checksum=checksum,
                    revision=0,
                    fence=1,
                    next_attempt_at=None,
                    created_at=datetime.now(UTC),
                    safe_payload=payload,
                )
            )
            return
        self._session.execute(
            update(table)
            .where(table.c.organization_id == organization_id, table.c.identity == identity)
            .values(
                aggregate_id=aggregate_id,
                state=record.state,
                checksum=checksum,
                revision=table.c.revision + 1,
                safe_payload=payload,
            )
        )

    def list(
        self,
        collection: str,
        organization_id: str,
        *,
        aggregate_id: str | None = None,
        state: str | None = None,
        limit: int = 10_000,
    ) -> list[tuple[str, JsonRecord]]:
        table = _table(collection)
        statement = select(table.c.identity, table.c.safe_payload).where(
            table.c.organization_id == organization_id
        )
        if aggregate_id is not None:
            statement = statement.where(table.c.aggregate_id == aggregate_id)
        if state is not None:
            statement = statement.where(table.c.state == state)
        rows = self._session.execute(statement.order_by(table.c.identity).limit(limit)).all()
        result: list[tuple[str, JsonRecord]] = []
        for row in rows:
            value = decode(row.safe_payload)
            if isinstance(value, JsonRecord):
                result.append((str(row.identity), value))
        return result

    def count(
        self, collection: str, organization_id: str, *, aggregate_id: str | None = None
    ) -> int:
        table = _table(collection)
        statement = select(func.count()).where(table.c.organization_id == organization_id)
        if aggregate_id is not None:
            statement = statement.where(table.c.aggregate_id == aggregate_id)
        return int(self._session.execute(statement).scalar_one())


__all__ = ["InMemoryRecordRepository", "SqlRecordRepository"]
