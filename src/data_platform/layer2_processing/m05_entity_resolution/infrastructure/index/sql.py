"""Persistent tenant-scoped blocking and reverse-impact index."""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import (
    BLOCK_ENTRIES,
)

#: Rows/keys per statement: bounded parameter count per round trip.
_CHUNK = 500


class SqlBlockingIndex:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def add(
        self,
        organization_id: str,
        digest_key: str,
        member_id: str,
        *,
        block_code: str = "REGISTERED_BLOCK",
        block_version: str = "1.0",
        evidence_root: str | None = None,
    ) -> None:
        with self._session_factory() as session:
            existing = session.execute(
                select(BLOCK_ENTRIES.c.member_version_id).where(
                    BLOCK_ENTRIES.c.organization_id == organization_id,
                    BLOCK_ENTRIES.c.block_digest == digest_key,
                    BLOCK_ENTRIES.c.member_version_id == member_id,
                )
            ).scalar_one_or_none()
            if existing is None:
                session.execute(
                    insert(BLOCK_ENTRIES).values(
                        organization_id=organization_id,
                        block_digest=digest_key,
                        member_version_id=member_id,
                        block_code=block_code,
                        block_version=block_version,
                        evidence_root=evidence_root or digest_key,
                        state="ACTIVE",
                        created_at=datetime.now(UTC),
                    )
                )
            else:
                session.execute(
                    update(BLOCK_ENTRIES)
                    .where(
                        BLOCK_ENTRIES.c.organization_id == organization_id,
                        BLOCK_ENTRIES.c.block_digest == digest_key,
                        BLOCK_ENTRIES.c.member_version_id == member_id,
                    )
                    .values(state="ACTIVE")
                )
            session.commit()

    def add_many(
        self, organization_id: str, entries: Iterable[tuple[str, str, str, str, str]]
    ) -> None:
        """Upsert ``(digest_key, member_id, block_code, block_version, evidence_root)`` rows.

        One statement per chunk instead of a select/insert/commit round trip per
        member and block: a Mongo page adds thousands of block entries.
        """
        rows = {
            (digest_key, member_id): {
                "organization_id": organization_id,
                "block_digest": digest_key,
                "member_version_id": member_id,
                "block_code": block_code,
                "block_version": block_version,
                "evidence_root": evidence_root or digest_key,
                "state": "ACTIVE",
                "created_at": datetime.now(UTC),
            }
            for digest_key, member_id, block_code, block_version, evidence_root in entries
        }
        if not rows:
            return
        values = [rows[key] for key in sorted(rows)]
        with self._session_factory() as session:
            dialect = session.get_bind().dialect.name
            upsert: Any = postgresql_insert if dialect == "postgresql" else sqlite_insert
            for start in range(0, len(values), _CHUNK):
                statement = upsert(BLOCK_ENTRIES).values(values[start : start + _CHUNK])
                session.execute(
                    statement.on_conflict_do_update(
                        index_elements=[
                            BLOCK_ENTRIES.c.organization_id,
                            BLOCK_ENTRIES.c.block_digest,
                            BLOCK_ENTRIES.c.member_version_id,
                        ],
                        set_={"state": "ACTIVE"},
                    )
                )
            session.commit()

    def lookup_many(
        self, organization_id: str, digest_keys: Iterable[str], limit: int
    ) -> dict[str, tuple[str, ...]]:
        """Return the first ``limit`` active members (by id) of every key in one pass."""
        keys = sorted(set(digest_keys))
        found: dict[str, list[str]] = {key: [] for key in keys}
        if not keys:
            return {}
        with self._session_factory() as session:
            for start in range(0, len(keys), _CHUNK):
                chunk = keys[start : start + _CHUNK]
                ranked = (
                    select(
                        BLOCK_ENTRIES.c.block_digest,
                        BLOCK_ENTRIES.c.member_version_id,
                        func.row_number()
                        .over(
                            partition_by=BLOCK_ENTRIES.c.block_digest,
                            order_by=BLOCK_ENTRIES.c.member_version_id,
                        )
                        .label("position"),
                    )
                    .where(
                        BLOCK_ENTRIES.c.organization_id == organization_id,
                        BLOCK_ENTRIES.c.block_digest.in_(chunk),
                        BLOCK_ENTRIES.c.state == "ACTIVE",
                    )
                    .subquery()
                )
                for digest_key, member_id in session.execute(
                    select(ranked.c.block_digest, ranked.c.member_version_id)
                    .where(ranked.c.position <= limit)
                    .order_by(ranked.c.block_digest, ranked.c.member_version_id)
                ):
                    found[digest_key].append(member_id)
        return {key: tuple(members) for key, members in found.items()}

    def supersede_many(self, organization_id: str, member_ids: Iterable[str]) -> None:
        identifiers = sorted(set(member_ids))
        if not identifiers:
            return
        with self._session_factory() as session:
            for start in range(0, len(identifiers), _CHUNK):
                session.execute(
                    update(BLOCK_ENTRIES)
                    .where(
                        BLOCK_ENTRIES.c.organization_id == organization_id,
                        BLOCK_ENTRIES.c.member_version_id.in_(identifiers[start : start + _CHUNK]),
                        BLOCK_ENTRIES.c.state == "ACTIVE",
                    )
                    .values(state="SUPERSEDED")
                )
            session.commit()

    def lookup(self, organization_id: str, digest_key: str, limit: int) -> tuple[str, ...]:
        with self._session_factory() as session:
            return tuple(
                session.scalars(
                    select(BLOCK_ENTRIES.c.member_version_id)
                    .where(
                        BLOCK_ENTRIES.c.organization_id == organization_id,
                        BLOCK_ENTRIES.c.block_digest == digest_key,
                        BLOCK_ENTRIES.c.state == "ACTIVE",
                    )
                    .order_by(BLOCK_ENTRIES.c.member_version_id)
                    .limit(limit)
                )
            )

    def impacted(self, organization_id: str, member_id: str, limit: int) -> tuple[str, ...]:
        with self._session_factory() as session:
            keys = tuple(
                session.scalars(
                    select(BLOCK_ENTRIES.c.block_digest).where(
                        BLOCK_ENTRIES.c.organization_id == organization_id,
                        BLOCK_ENTRIES.c.member_version_id == member_id,
                        BLOCK_ENTRIES.c.state == "ACTIVE",
                    )
                )
            )
            if not keys:
                return ()
            return tuple(
                session.scalars(
                    select(BLOCK_ENTRIES.c.member_version_id)
                    .where(
                        BLOCK_ENTRIES.c.organization_id == organization_id,
                        BLOCK_ENTRIES.c.block_digest.in_(keys),
                        BLOCK_ENTRIES.c.member_version_id != member_id,
                        BLOCK_ENTRIES.c.state == "ACTIVE",
                    )
                    .distinct()
                    .order_by(BLOCK_ENTRIES.c.member_version_id)
                    .limit(limit)
                )
            )

    def supersede(self, organization_id: str, member_id: str) -> None:
        with self._session_factory() as session:
            session.execute(
                update(BLOCK_ENTRIES)
                .where(
                    BLOCK_ENTRIES.c.organization_id == organization_id,
                    BLOCK_ENTRIES.c.member_version_id == member_id,
                    BLOCK_ENTRIES.c.state == "ACTIVE",
                )
                .values(state="SUPERSEDED")
            )
            session.commit()


__all__ = ["SqlBlockingIndex"]
