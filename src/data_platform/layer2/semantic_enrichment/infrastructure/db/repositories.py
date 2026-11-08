"""In-memory and SQL implementations of the M06 semantic store."""

import json
from collections import defaultdict
from hashlib import sha256
from threading import RLock
from typing import Any, ClassVar

from pydantic import TypeAdapter
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_platform.layer2.semantic_enrichment.domain.artifacts import SemanticArtifact
from data_platform.layer2.semantic_enrichment.domain.sessions import SemanticSession, WorkUnit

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
