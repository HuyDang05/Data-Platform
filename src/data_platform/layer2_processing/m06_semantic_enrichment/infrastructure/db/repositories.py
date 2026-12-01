"""In-memory and SQL implementations of the M06 semantic store."""

import json
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from hashlib import sha256
from threading import RLock
from typing import Any, ClassVar

from pydantic import TypeAdapter
from sqlalchemy import func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m06_semantic_enrichment.domain.artifacts import (
    SemanticArtifact,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.sessions import (
    SemanticSession,
    WorkUnit,
)

from . import models

_KNOWN_TYPES: dict[str, TypeAdapter[Any]] = {
    "SemanticArtifact": TypeAdapter(SemanticArtifact),
    "SemanticSession": TypeAdapter(SemanticSession),
    "WorkUnit": TypeAdapter(WorkUnit),
}


def _work_session_id(value: WorkUnit) -> str:
    session = value.identity.session
    return f"{session.run_id}:{session.step_id}:{session.generation}"


def _encode(value: Any) -> bytes:
    adapter = _KNOWN_TYPES.get(type(value).__name__, TypeAdapter(type(value)))
    body = json.loads(adapter.dump_json(value))
    return json.dumps(
        {"type": type(value).__name__, "body": body}, sort_keys=True, separators=(",", ":")
    ).encode()


def _decode(payload: bytes | None) -> Any:
    if payload is None:
        raise ValueError("L2-M06-DURABLE-PAYLOAD-MISSING")
    envelope = json.loads(payload)
    adapter = _KNOWN_TYPES.get(str(envelope.get("type")))
    return (
        envelope.get("body") if adapter is None else adapter.validate_python(envelope.get("body"))
    )


def _values(organization_id: str, identity: str, value: Any) -> dict[str, object]:
    payload = _encode(value)
    return {
        "organization_id": organization_id,
        "identity": identity,
        "session_id": str(getattr(value, "session_id", "")) or None,
        "state": str(getattr(value, "state", "ACTIVE")),
        "checksum": sha256(payload).hexdigest(),
        "revision": int(getattr(value, "revision", 0)),
        "created_at": func.now(),
        "safe_payload": payload,
    }


class InMemorySemanticStore:
    def __init__(self) -> None:
        self.lock = RLock()
        self.collections: dict[str, dict[tuple[str, str], Any]] = defaultdict(dict)

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        return self.collections[collection].get((organization_id, object_id))

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        with self.lock:
            key = (organization_id, object_id)
            prior = self.collections[collection].get(key)
            if prior is not None and prior != value:
                raise ValueError("append-only identity collision")
            self.collections[collection][key] = value

    def upsert(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        with self.lock:
            self.collections[collection][(organization_id, object_id)] = value

    def list_collection(
        self, collection: str, organization_id: str, *, limit: int = 500
    ) -> tuple[Any, ...]:
        return tuple(
            value
            for (owner, _), value in sorted(self.collections[collection].items())
            if owner == organization_id
        )[:limit]

    def get_many(
        self, collection: str, organization_id: str, object_ids: Sequence[str]
    ) -> dict[str, Any]:
        found = self.collections[collection]
        return {
            object_id: found[(organization_id, object_id)]
            for object_id in object_ids
            if (organization_id, object_id) in found
        }

    def append_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        for object_id, value in values:
            self.append(collection, organization_id, object_id, value)

    def upsert_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        for object_id, value in values:
            self.upsert(collection, organization_id, object_id, value)

    def count_collection(self, collection: str, organization_id: str) -> int:
        return sum(1 for owner, _ in self.collections[collection] if owner == organization_id)

    def list_raw_collection(self, collection: str, organization_id: str) -> tuple[Any, ...]:
        return self.list_collection(collection, organization_id, limit=10_000_000)

    def compare_and_swap_head(
        self,
        organization_id: str,
        logical_id: str,
        expected_artifact_id: str,
        artifact: SemanticArtifact,
    ) -> None:
        with self.lock:
            key = (organization_id, logical_id)
            prior = self.collections["artifact_heads"].get(key)
            current = "" if prior is None else prior.identity.artifact_id
            if current != expected_artifact_id:
                raise ValueError("stale semantic artifact head")
            self.collections["artifact_heads"][key] = artifact

    def get_session(self, organization_id: str, session_id: str) -> SemanticSession | None:
        value = self.get("sessions", organization_id, session_id)
        return value if isinstance(value, SemanticSession) else None

    def list_work(self, organization_id: str, session_id: str) -> tuple[WorkUnit, ...]:
        return tuple(
            item
            for item in self.list_collection("work_units", organization_id)
            if isinstance(item, WorkUnit) and _work_session_id(item) == session_id
        )


class SqlSemanticStore:
    _TABLES: ClassVar[dict[str, Any]] = {
        name.lower(): table
        for name, table in vars(models).items()
        if name.isupper() and hasattr(table, "c")
    }

    def __init__(self, session: Session) -> None:
        self._session = session

    def _table(self, collection: str) -> Any:
        if collection not in self._TABLES:
            raise ValueError("unknown M06 collection")
        return self._TABLES[collection]

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        table = self._table(collection)
        row = self._session.execute(
            select(table.c.safe_payload).where(
                table.c.organization_id == organization_id, table.c.identity == object_id
            )
        ).scalar_one_or_none()
        return None if row is None else _decode(row)

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        prior = self.get(collection, organization_id, object_id)
        if prior is not None:
            if _encode(prior) != _encode(value):
                raise ValueError("append-only identity collision")
            return
        self._session.execute(
            insert(self._table(collection)).values(**_values(organization_id, object_id, value))
        )

    def upsert(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        table = self._table(collection)
        values = _values(organization_id, object_id, value)
        if self.get(collection, organization_id, object_id) is None:
            self._session.execute(insert(table).values(**values))
            return
        self._session.execute(
            update(table)
            .where(table.c.organization_id == organization_id, table.c.identity == object_id)
            .values(
                safe_payload=values["safe_payload"],
                checksum=values["checksum"],
                state=values["state"],
                revision=table.c.revision + 1,
            )
        )

    def list_collection(
        self, collection: str, organization_id: str, *, limit: int = 500
    ) -> tuple[Any, ...]:
        table = self._table(collection)
        rows = self._session.execute(
            select(table.c.safe_payload)
            .where(table.c.organization_id == organization_id)
            .order_by(table.c.identity)
            .limit(limit)
        ).scalars()
        return tuple(_decode(item) for item in rows)

    def get_many(
        self, collection: str, organization_id: str, object_ids: Sequence[str]
    ) -> dict[str, Any]:
        table = self._table(collection)
        found: dict[str, Any] = {}
        unique = tuple(dict.fromkeys(object_ids))
        for start in range(0, len(unique), 5_000):
            rows = self._session.execute(
                select(table.c.identity, table.c.safe_payload).where(
                    table.c.organization_id == organization_id,
                    table.c.identity.in_(unique[start : start + 5_000]),
                )
            ).all()
            found.update({str(row.identity): _decode(row.safe_payload) for row in rows})
        return found

    def append_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        """Insert immutable rows in bulk; identical existing rows are accepted."""
        table = self._table(collection)
        rows: dict[str, dict[str, object]] = {}
        now = datetime.now(UTC)
        for object_id, value in values:
            row = {**_values(organization_id, object_id, value), "created_at": now}
            prior = rows.get(object_id)
            if prior is not None and prior["checksum"] != row["checksum"]:
                raise ValueError("append-only identity collision")
            rows[object_id] = row
        pending = tuple(rows.values())
        for start in range(0, len(pending), 2_000):
            chunk = pending[start : start + 2_000]
            existing: dict[str, str] = {
                str(found[0]): str(found[1])
                for found in self._session.execute(
                    select(table.c.identity, table.c.checksum).where(
                        table.c.organization_id == organization_id,
                        table.c.identity.in_(tuple(str(row["identity"]) for row in chunk)),
                    )
                ).all()
            }
            new_rows = []
            for row in chunk:
                checksum = existing.get(str(row["identity"]))
                if checksum is None:
                    new_rows.append(row)
                elif checksum != row["checksum"]:
                    raise ValueError("append-only identity collision")
            if new_rows:
                self._session.execute(insert(table), new_rows)

    def upsert_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None:
        table = self._table(collection)
        now = datetime.now(UTC)
        rows = {
            object_id: {**_values(organization_id, object_id, value), "created_at": now}
            for object_id, value in values
        }
        pending = tuple(rows.values())
        for start in range(0, len(pending), 2_000):
            statement = pg_insert(table).values(pending[start : start + 2_000])
            self._session.execute(
                statement.on_conflict_do_update(
                    index_elements=[table.c.organization_id, table.c.identity],
                    set_={
                        "safe_payload": statement.excluded.safe_payload,
                        "checksum": statement.excluded.checksum,
                        "state": statement.excluded.state,
                        "revision": table.c.revision + 1,
                    },
                )
            )

    def count_collection(self, collection: str, organization_id: str) -> int:
        table = self._table(collection)
        return int(
            self._session.execute(
                select(func.count())
                .select_from(table)
                .where(table.c.organization_id == organization_id)
            ).scalar_one()
        )

    def list_raw_collection(self, collection: str, organization_id: str) -> tuple[Any, ...]:
        table = self._table(collection)
        rows = self._session.execute(
            select(table.c.safe_payload)
            .where(table.c.organization_id == organization_id)
            .order_by(table.c.identity)
            .execution_options(yield_per=2000)
        )
        return tuple(json.loads(row.safe_payload).get("body") for row in rows)

    def compare_and_swap_head(
        self,
        organization_id: str,
        logical_id: str,
        expected_artifact_id: str,
        artifact: SemanticArtifact,
    ) -> None:
        table = self._table("artifact_heads")
        payload = self._session.execute(
            select(table.c.safe_payload)
            .where(
                table.c.organization_id == organization_id,
                table.c.identity == logical_id,
            )
            .with_for_update()
        ).scalar_one_or_none()
        prior = None if payload is None else _decode(payload)
        current = "" if prior is None else prior.identity.artifact_id
        if current != expected_artifact_id:
            raise ValueError("stale semantic artifact head")
        if prior is None:
            try:
                with self._session.begin_nested():
                    self._session.execute(
                        insert(table).values(**_values(organization_id, logical_id, artifact))
                    )
            except IntegrityError:
                raise ValueError("stale semantic artifact head") from None
            return
        encoded = _encode(artifact)
        self._session.execute(
            update(table)
            .where(
                table.c.organization_id == organization_id,
                table.c.identity == logical_id,
            )
            .values(
                safe_payload=encoded,
                checksum=sha256(encoded).hexdigest(),
                state=str(getattr(artifact, "state", "ACTIVE")),
                revision=table.c.revision + 1,
            )
        )

    def get_session(self, organization_id: str, session_id: str) -> SemanticSession | None:
        value = self.get("sessions", organization_id, session_id)
        return value if isinstance(value, SemanticSession) else None

    def list_work(self, organization_id: str, session_id: str) -> tuple[WorkUnit, ...]:
        return tuple(
            item
            for item in self.list_collection("work_units", organization_id)
            if isinstance(item, WorkUnit) and _work_session_id(item) == session_id
        )


__all__ = ["InMemorySemanticStore", "SqlSemanticStore"]
