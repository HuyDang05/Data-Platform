"""Collection store over the owned ``m07_*`` tables (SQL and in-memory twins).

Every row keeps its JSON body in ``safe_payload`` (text, vectors and citation
maps are tenant-scoped internal state, never exposed raw by public readers).
Immutable collections are append-only with checksum-checked idempotence: a
re-delivered step writing the same content is accepted, different content
under one identity is rejected.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from hashlib import sha256
from threading import RLock
from typing import Any

from sqlalchemy import func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from . import models

#: Logical collection -> owned table.
COLLECTIONS: dict[str, Any] = {
    "sessions": models.SESSIONS,
    "chunk_sets": models.CHUNK_SETS,
    "chunks": models.CHUNKS,
    "citations": models.CITATIONS,
    "links": models.LINKS,
    "exclusions": models.EXCLUSIONS,
    "jobs": models.EMBEDDING_JOBS,
    "descriptors": models.DESCRIPTORS,
    "shards": models.VECTOR_SHARDS,
    "cache": models.CACHE_ENTRIES,
    "checkpoints": models.CHECKPOINTS,
    "inbox": models.COMMAND_INBOX,
    "effects": models.EFFECTS,
    "outbox": models.OUTBOX,
}


def _payload(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def _row(organization_id: str, identity: str, value: Any, now: datetime) -> dict[str, Any]:
    if len(identity) > 512:
        raise ValueError("M07 identity exceeds 512 characters")
    payload = _payload(value)
    state = str(value.get("state", "ACTIVE")) if isinstance(value, dict) else "ACTIVE"
    aggregate = value.get("aggregate_id") if isinstance(value, dict) else None
    return {
        "organization_id": organization_id,
        "identity": identity,
        "aggregate_id": None if aggregate is None else str(aggregate)[:128],
        "state": state[:48],
        "checksum": sha256(payload).hexdigest(),
        "revision": 0,
        "fence": 1,
        "created_at": now,
        "safe_payload": payload,
    }


def _table(collection: str) -> Any:
    table = COLLECTIONS.get(collection)
    if table is None:
        raise ValueError("unknown M07 collection")
    return table


class InMemoryM07Store:
    def __init__(self) -> None:
        self.lock = RLock()
        self.collections: dict[str, dict[tuple[str, str], Any]] = defaultdict(dict)

    @staticmethod
    def _copy(value: Any) -> Any:
        return json.loads(_payload(value))

    def get(self, collection: str, organization_id: str, identity: str) -> Any | None:
        _table(collection)
        value = self.collections[collection].get((organization_id, identity))
        return None if value is None else self._copy(value)

    def get_many(
        self, collection: str, organization_id: str, identities: Sequence[str]
    ) -> dict[str, Any]:
        _table(collection)
        found = self.collections[collection]
        return {
            identity: self._copy(found[(organization_id, identity)])
            for identity in dict.fromkeys(identities)
            if (organization_id, identity) in found
        }

    def append_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        _table(collection)
        with self.lock:
            for identity, value in values:
                key = (organization_id, identity)
                prior = self.collections[collection].get(key)
                if prior is not None and _payload(prior) != _payload(value):
                    raise ValueError("append-only identity collision")
                self.collections[collection][key] = self._copy(value)

    def append(self, collection: str, organization_id: str, identity: str, value: Any) -> None:
        self.append_many(collection, organization_id, ((identity, value),))

    def upsert_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        _table(collection)
        with self.lock:
            for identity, value in values:
                self.collections[collection][(organization_id, identity)] = self._copy(value)

    def upsert(self, collection: str, organization_id: str, identity: str, value: Any) -> None:
        self.upsert_many(collection, organization_id, ((identity, value),))

    def list_prefixed(self, collection: str, organization_id: str, prefix: str) -> dict[str, Any]:
        _table(collection)
        return {
            identity: self._copy(value)
            for (owner, identity), value in sorted(self.collections[collection].items())
            if owner == organization_id and identity.startswith(prefix)
        }

    def count(self, collection: str, organization_id: str, prefix: str = "") -> int:
        _table(collection)
        return sum(
            1
            for owner, identity in self.collections[collection]
            if owner == organization_id and identity.startswith(prefix)
        )


class SqlM07Store:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, collection: str, organization_id: str, identity: str) -> Any | None:
        table = _table(collection)
        payload = self._session.execute(
            select(table.c.safe_payload).where(
                table.c.organization_id == organization_id, table.c.identity == identity
            )
        ).scalar_one_or_none()
        return None if payload is None else json.loads(payload)

    def get_many(
        self, collection: str, organization_id: str, identities: Sequence[str]
    ) -> dict[str, Any]:
        table = _table(collection)
        unique = tuple(dict.fromkeys(identities))
        found: dict[str, Any] = {}
        for start in range(0, len(unique), 2_000):
            rows = self._session.execute(
                select(table.c.identity, table.c.safe_payload).where(
                    table.c.organization_id == organization_id,
                    table.c.identity.in_(unique[start : start + 2_000]),
                )
            ).all()
            found.update({str(row.identity): json.loads(row.safe_payload) for row in rows})
        return found

    def append_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        table = _table(collection)
        now = datetime.now(UTC)
        rows: dict[str, dict[str, Any]] = {}
        for identity, value in values:
            row = _row(organization_id, identity, value, now)
            prior = rows.get(identity)
            if prior is not None and prior["checksum"] != row["checksum"]:
                raise ValueError("append-only identity collision")
            rows[identity] = row
        pending = tuple(rows.values())
        for start in range(0, len(pending), 1_000):
            chunk = pending[start : start + 1_000]
            existing = {
                str(identity): str(checksum)
                for identity, checksum in self._session.execute(
                    select(table.c.identity, table.c.checksum).where(
                        table.c.organization_id == organization_id,
                        table.c.identity.in_(tuple(str(row["identity"]) for row in chunk)),
                    )
                ).all()
            }
            fresh = []
            for row in chunk:
                checksum = existing.get(str(row["identity"]))
                if checksum is None:
                    fresh.append(row)
                elif checksum != row["checksum"]:
                    raise ValueError("append-only identity collision")
            if fresh:
                self._session.execute(insert(table), fresh)

    def append(self, collection: str, organization_id: str, identity: str, value: Any) -> None:
        self.append_many(collection, organization_id, ((identity, value),))

    def upsert_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        table = _table(collection)
        now = datetime.now(UTC)
        rows = {identity: _row(organization_id, identity, value, now) for identity, value in values}
        pending = tuple(rows.values())
        for start in range(0, len(pending), 1_000):
            statement = pg_insert(table).values(pending[start : start + 1_000])
            self._session.execute(
                statement.on_conflict_do_update(
                    index_elements=[table.c.organization_id, table.c.identity],
                    set_={
                        "safe_payload": statement.excluded.safe_payload,
                        "checksum": statement.excluded.checksum,
                        "state": statement.excluded.state,
                        "aggregate_id": statement.excluded.aggregate_id,
                        "revision": table.c.revision + 1,
                    },
                )
            )

    def upsert(self, collection: str, organization_id: str, identity: str, value: Any) -> None:
        self.upsert_many(collection, organization_id, ((identity, value),))

    def list_prefixed(self, collection: str, organization_id: str, prefix: str) -> dict[str, Any]:
        table = _table(collection)
        escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        rows = self._session.execute(
            select(table.c.identity, table.c.safe_payload)
            .where(
                table.c.organization_id == organization_id,
                table.c.identity.like(f"{escaped}%", escape="\\"),
            )
            .order_by(table.c.identity)
            .execution_options(yield_per=1_000)
        )
        return {str(row.identity): json.loads(row.safe_payload) for row in rows}

    def count(self, collection: str, organization_id: str, prefix: str = "") -> int:
        table = _table(collection)
        statement = (
            select(func.count())
            .select_from(table)
            .where(table.c.organization_id == organization_id)
        )
        if prefix:
            escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            statement = statement.where(table.c.identity.like(f"{escaped}%", escape="\\"))
        return int(self._session.execute(statement).scalar_one())


class _StoreUnitOfWork:
    def __init__(self, store: Any, session: Session | None = None) -> None:
        self.store = store
        self._session = session
        self._committed = False

    def __enter__(self) -> _StoreUnitOfWork:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self._session is None:
            return
        if exc_type is not None or not self._committed:
            self._session.rollback()
        self._session.close()

    def commit(self) -> None:
        if self._session is not None:
            self._session.commit()
        self._committed = True


class InMemoryM07StoreUnitOfWorkFactory:
    def __init__(self, store: InMemoryM07Store | None = None) -> None:
        self.store = store or InMemoryM07Store()

    def __call__(self) -> _StoreUnitOfWork:
        return _StoreUnitOfWork(self.store)


class SqlM07StoreUnitOfWorkFactory:
    def __init__(self, session_factory: Any) -> None:
        self._session_factory = session_factory

    def __call__(self) -> _StoreUnitOfWork:
        session = self._session_factory()
        return _StoreUnitOfWork(SqlM07Store(session), session)


__all__ = [
    "COLLECTIONS",
    "InMemoryM07Store",
    "InMemoryM07StoreUnitOfWorkFactory",
    "SqlM07Store",
    "SqlM07StoreUnitOfWorkFactory",
]
