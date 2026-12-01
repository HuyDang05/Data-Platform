"""Generic in-memory and SQL repositories for M07-owned envelopes."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import insert, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class StoredEnvelope:
    organization_id: str
    identity: str
    aggregate_id: str | None
    state: str
    checksum: str
    revision: int
    fence: int
    created_at: Any
    safe_payload: bytes | None = None


class InMemoryRepository:
    def __init__(self) -> None:
        self._values: dict[tuple[str, str], Any] = {}

    def get(self, organization_id: str, identity: str) -> Any | None:
        return self._values.get((organization_id, identity))

    def add(self, value: Any) -> None:
        key = (value.organization_id, value.identity)
        if key in self._values:
            raise ValueError("duplicate M07 identity")
        self._values[key] = value

    def compare_and_set(self, identity: str, expected_version: int, value: Any) -> bool:
        key = (value.organization_id, identity)
        current = self._values.get(key)
        if current is None or current.revision != expected_version:
            return False
        self._values[key] = value
        return True


class SqlRepository:
    def __init__(self, session: Session, table: Any) -> None:
        self._session, self._table = session, table

    def get(self, organization_id: str, identity: str) -> StoredEnvelope | None:
        row = (
            self._session.execute(
                select(self._table).where(
                    self._table.c.organization_id == organization_id,
                    self._table.c.identity == identity,
                )
            )
            .mappings()
            .one_or_none()
        )
        return StoredEnvelope(**row) if row else None

    def add(self, value: StoredEnvelope) -> None:
        self._session.execute(insert(self._table).values(**asdict(value)))

    def compare_and_set(self, identity: str, expected_version: int, value: StoredEnvelope) -> bool:
        result = self._session.execute(
            update(self._table)
            .where(
                self._table.c.organization_id == value.organization_id,
                self._table.c.identity == identity,
                self._table.c.revision == expected_version,
                self._table.c.fence == value.fence,
            )
            .values(**asdict(value))
        )
        return isinstance(result, CursorResult) and result.rowcount == 1


__all__ = ["InMemoryRepository", "SqlRepository", "StoredEnvelope"]
