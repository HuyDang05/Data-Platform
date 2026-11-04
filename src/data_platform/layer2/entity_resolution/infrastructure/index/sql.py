"""Persistent tenant-scoped blocking and reverse-impact index."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from data_platform.layer2.entity_resolution.infrastructure.db.models import BLOCK_ENTRIES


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
