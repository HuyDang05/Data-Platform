import json
from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from threading import RLock
from typing import Any, ClassVar

from pydantic import TypeAdapter
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from data_platform.layer2.entity_resolution.application.models import WorkResult
from data_platform.layer2.entity_resolution.domain import ResolutionSession
from data_platform.layer2.entity_resolution.public.v1 import (
    EntityResolutionBatchPageV1,
    EntityResolutionBatchReadRequestV1,
    EntityResolutionBatchReferenceV1,
)

from . import models

_KNOWN_TYPES: dict[str, TypeAdapter[Any]] = {
    "ResolutionSession": TypeAdapter(ResolutionSession),
    "WorkResult": TypeAdapter(WorkResult),
}
_BATCH = TypeAdapter(EntityResolutionBatchReferenceV1)
_PAGE = TypeAdapter(EntityResolutionBatchPageV1)


def _encode(value: Any) -> bytes:
    name = type(value).__name__
    adapter = _KNOWN_TYPES.get(name, TypeAdapter(type(value)))
    body = json.loads(adapter.dump_json(value))
    return json.dumps({"type": name, "body": body}, sort_keys=True, separators=(",", ":")).encode()


def _canonical_body(value: Any) -> Any:
    adapter = _KNOWN_TYPES.get(type(value).__name__, TypeAdapter(type(value)))
    return json.loads(adapter.dump_json(value))


def _decode(payload: bytes | None) -> Any:
    if payload is None:
        raise ValueError("L2-M05-DURABLE-PAYLOAD-MISSING")
    envelope = json.loads(payload)
    adapter = _KNOWN_TYPES.get(str(envelope.get("type")))
    if adapter is None:
        return envelope.get("body")
    return adapter.validate_python(envelope.get("body"))


def _values(
    organization_id: str,
    identity: str,
    payload: bytes,
    *,
    session_id: str | None = None,
    state: str = "ACTIVE",
    revision: int = 0,
) -> dict[str, object]:
    return {
        "organization_id": organization_id,
        "identity": identity,
        "session_id": session_id,
        "state": state,
        "checksum": sha256(payload).hexdigest(),
        "revision": revision,
        "created_at": datetime.now(UTC),
        "safe_payload": payload,
    }


class InMemoryResolutionStore:
    def __init__(self) -> None:
        self.lock = RLock()
        self.collections: dict[str, dict[tuple[str, str], Any]] = defaultdict(dict)
        self.heads: dict[tuple[str, str], Any] = {}
        self.batches: dict[tuple[str, str], EntityResolutionBatchReferenceV1] = {}
        self.pages: dict[tuple[str, str, str | None], EntityResolutionBatchPageV1] = {}

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        if collection == "entity_heads":
            return self.heads.get((organization_id, object_id))
        return self.collections[collection].get((organization_id, object_id))

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        with self.lock:
            key = (organization_id, object_id)
            existing = self.collections[collection].get(key)
            if existing is not None and existing != value:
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

    def compare_and_swap(
        self, organization_id: str, entity_id: str, expected: str | None, value: Any
    ) -> None:
        with self.lock:
            current = self.heads.get((organization_id, entity_id))
            current_checksum = (
                None
                if current is None
                else getattr(current, "checksum", getattr(current, "snapshot_checksum", None))
            )
            if current_checksum != expected:
                raise ValueError("stale entity head")
            self.heads[(organization_id, entity_id)] = value

    def get_batch(
        self, organization_id: str, batch_id: str
    ) -> EntityResolutionBatchReferenceV1 | None:
        return self.batches.get((organization_id, batch_id))

    def put_batch(self, reference: EntityResolutionBatchReferenceV1) -> None:
        key = (reference.organization_id, str(reference.batch_id))
        existing = self.batches.get(key)
        if existing is not None and existing != reference:
            raise ValueError("batch identity collision")
        self.batches[key] = reference

    def put_page(self, page: EntityResolutionBatchPageV1, *, cursor: str | None = None) -> None:
        if self.get_batch(page.organization_id, str(page.batch_id)) is None:
            raise ValueError("cannot expose page before terminal batch seal")
        self.pages[(page.organization_id, str(page.batch_id), cursor)] = page

    def read_page(
        self, request: EntityResolutionBatchReadRequestV1
    ) -> EntityResolutionBatchPageV1 | None:
        batch = self.batches.get((request.organization_id, str(request.batch_id)))
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        return self.pages.get((request.organization_id, str(request.batch_id), request.cursor))


class SqlResolutionStore:
    """Durable generic collection store for the append-only M05 application port."""

    _TABLES: ClassVar[dict[str, Any]] = {
        name.lower(): table
        for name, table in vars(models).items()
        if name.isupper() and hasattr(table, "c")
    }

    def __init__(self, session: Session) -> None:
        self._session = session

    def _table(self, collection: str) -> Any:
        try:
            return self._TABLES[collection]
        except KeyError as error:
            raise ValueError("unknown M05 collection") from error

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        table = self._table(collection)
        row = (
            self._session.execute(
                select(table).where(
                    table.c.organization_id == organization_id,
                    table.c.identity == str(object_id),
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else _decode(row.safe_payload)

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        table = self._table(collection)
        prior = self.get(collection, organization_id, str(object_id))
        if prior is not None:
            if _canonical_body(prior) != _canonical_body(value):
                raise ValueError("append-only identity collision")
            return
        payload = _encode(value)
        session_id = getattr(value, "session_id", None)
        state = str(getattr(value, "state", "ACTIVE"))
        revision = int(getattr(value, "revision", 0))
        self._session.execute(
            insert(table).values(
                **_values(
                    organization_id,
                    str(object_id),
                    payload,
                    session_id=str(session_id) if session_id is not None else None,
                    state=state,
                    revision=revision,
                )
            )
        )

    def upsert(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        table = self._table(collection)
        payload = _encode(value)
        row = self._session.execute(
            select(table.c.identity).where(
                table.c.organization_id == organization_id,
                table.c.identity == str(object_id),
            )
        ).scalar_one_or_none()
        values = _values(organization_id, str(object_id), payload)
        if row is None:
            self._session.execute(insert(table).values(**values))
            return
        self._session.execute(
            update(table)
            .where(
                table.c.organization_id == organization_id,
                table.c.identity == str(object_id),
            )
            .values(
                safe_payload=payload,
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
        ).all()
        return tuple(_decode(row.safe_payload) for row in rows)

    def compare_and_swap(
        self, organization_id: str, entity_id: str, expected: str | None, value: Any
    ) -> None:
        table = self._TABLES["entity_heads"]
        row = (
            self._session.execute(
                select(table).where(
                    table.c.organization_id == organization_id,
                    table.c.identity == entity_id,
                )
            )
            .mappings()
            .one_or_none()
        )
        current_checksum = None if row is None else row.checksum
        if current_checksum != expected:
            raise ValueError("stale entity head")
        payload = _encode(value)
        checksum = str(
            getattr(
                value,
                "checksum",
                getattr(value, "snapshot_checksum", sha256(payload).hexdigest()),
            )
        )
        if row is None:
            values = _values(organization_id, entity_id, payload)
            values["checksum"] = checksum
            self._session.execute(insert(table).values(**values))
            return
        self._session.execute(
            update(table)
            .where(
                table.c.organization_id == organization_id,
                table.c.identity == entity_id,
                table.c.checksum == expected,
            )
            .values(
                safe_payload=payload,
                checksum=checksum,
                revision=table.c.revision + 1,
            )
        )

    def get_batch(
        self, organization_id: str, batch_id: str
    ) -> EntityResolutionBatchReferenceV1 | None:
        row = (
            self._session.execute(
                select(self._TABLES["batches"]).where(
                    self._TABLES["batches"].c.organization_id == organization_id,
                    self._TABLES["batches"].c.identity == str(batch_id),
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return _BATCH.validate_json(row.safe_payload)

    def put_batch(self, reference: EntityResolutionBatchReferenceV1) -> None:
        body = _BATCH.dump_json(reference)
        existing = self.get_batch(reference.organization_id, str(reference.batch_id))
        if existing is not None:
            if existing != reference:
                raise ValueError("batch identity collision")
            return
        self._session.execute(
            insert(self._TABLES["batches"]).values(
                **_values(
                    reference.organization_id,
                    str(reference.batch_id),
                    body,
                    state="SEALED",
                )
            )
        )

    def put_page(self, page: EntityResolutionBatchPageV1, *, cursor: str | None = None) -> None:
        identity = f"{page.batch_id}:{cursor or 'ROOT'}"
        body = _PAGE.dump_json(page)
        self._session.execute(
            delete(self._TABLES["batch_pages"]).where(
                self._TABLES["batch_pages"].c.organization_id == page.organization_id,
                self._TABLES["batch_pages"].c.identity == identity,
            )
        )
        self._session.execute(
            insert(self._TABLES["batch_pages"]).values(
                **_values(page.organization_id, identity, body, state="SEALED")
            )
        )

    def read_page(
        self, request: EntityResolutionBatchReadRequestV1
    ) -> EntityResolutionBatchPageV1 | None:
        batch = self.get_batch(request.organization_id, str(request.batch_id))
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        identity = f"{request.batch_id}:{request.cursor or 'ROOT'}"
        row = (
            self._session.execute(
                select(self._TABLES["batch_pages"]).where(
                    self._TABLES["batch_pages"].c.organization_id == request.organization_id,
                    self._TABLES["batch_pages"].c.identity == identity,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else _PAGE.validate_json(row.safe_payload)


__all__ = ["InMemoryResolutionStore", "SqlResolutionStore"]
