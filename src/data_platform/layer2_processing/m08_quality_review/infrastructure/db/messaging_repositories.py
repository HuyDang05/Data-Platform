"""Transactional M08 inbox/outbox repositories."""

import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, cast

from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.ports.persistence import OutboxRecord

from .models import INBOX, OUTBOX


class InMemoryMessagingRepository:
    def __init__(self) -> None:
        self.inbox: set[tuple[str, str, str]] = set()
        self.outbox: dict[str, OutboxRecord] = {}
        self.audit: list[dict[str, str]] = []

    def add_inbox(self, organization_id: str, message_id: str, payload_digest: str) -> bool:
        key = (organization_id, message_id, payload_digest)
        if key in self.inbox:
            return False
        if any(
            owner == organization_id and identity == message_id for owner, identity, _ in self.inbox
        ):
            raise ConflictError("inbox identity conflict")
        self.inbox.add(key)
        return True

    def add_outbox(self, *args: object) -> None:
        if len(args) == 1 and isinstance(args[0], OutboxRecord):
            organization_id, record = "test", args[0]
        elif len(args) == 2 and isinstance(args[0], str) and isinstance(args[1], OutboxRecord):
            organization_id, record = args[0], args[1]
        else:
            raise TypeError("add_outbox expects record or organization_id, record")
        key = f"{organization_id}:{record.event_id}"
        prior = self.outbox.get(key)
        if prior is not None and prior != record:
            raise ConflictError("outbox identity conflict")
        self.outbox[key] = record

    def list_pending(self, organization_id: str, *, limit: int = 100) -> tuple[OutboxRecord, ...]:
        prefix = f"{organization_id}:"
        return tuple(
            value
            for key, value in sorted(self.outbox.items())
            if key.startswith(prefix) and value.state == "PENDING"
        )[:limit]

    def mark_published(self, organization_id: str, event_id: str) -> None:
        key = f"{organization_id}:{event_id}"
        record = self.outbox.get(key)
        if record is None:
            raise KeyError(event_id)
        self.outbox[key] = replace(record, state="PUBLISHED", revision=record.revision + 1)


def _payload(record: OutboxRecord) -> bytes:
    return json.dumps(asdict(record), sort_keys=True, separators=(",", ":")).encode()


class SqlMessagingRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_inbox(self, organization_id: str, message_id: str, payload_digest: str) -> bool:
        body = json.dumps({"payload_digest": payload_digest}, sort_keys=True).encode()
        try:
            with self._session.begin_nested():
                self._session.execute(
                    insert(INBOX).values(
                        organization_id=organization_id,
                        identity=message_id,
                        aggregate_id=None,
                        state="ACCEPTED",
                        checksum=sha256(body).hexdigest(),
                        revision=0,
                        fence=1,
                        next_attempt_at=None,
                        created_at=datetime.now(UTC),
                        safe_payload=body,
                    )
                )
            return True
        except IntegrityError:
            prior = self._session.execute(
                select(INBOX.c.safe_payload).where(
                    INBOX.c.organization_id == organization_id,
                    INBOX.c.identity == message_id,
                )
            ).scalar_one_or_none()
            if prior != body:
                raise ConflictError("inbox identity conflict") from None
            return False

    def add_outbox(self, organization_id: str, record: OutboxRecord) -> None:
        body = _payload(record)
        try:
            with self._session.begin_nested():
                self._session.execute(
                    insert(OUTBOX).values(
                        organization_id=organization_id,
                        identity=record.event_id,
                        aggregate_id=record.aggregate_id,
                        state=record.state,
                        checksum=sha256(body).hexdigest(),
                        revision=record.revision,
                        fence=1,
                        next_attempt_at=None,
                        created_at=datetime.now(UTC),
                        safe_payload=body,
                    )
                )
        except IntegrityError:
            prior = self._session.execute(
                select(OUTBOX.c.safe_payload).where(
                    OUTBOX.c.organization_id == organization_id,
                    OUTBOX.c.identity == record.event_id,
                )
            ).scalar_one_or_none()
            if prior != body:
                raise ConflictError("outbox identity conflict") from None

    def list_pending(self, organization_id: str, *, limit: int = 100) -> tuple[OutboxRecord, ...]:
        payloads = self._session.execute(
            select(OUTBOX.c.safe_payload)
            .where(OUTBOX.c.organization_id == organization_id, OUTBOX.c.state == "PENDING")
            .order_by(OUTBOX.c.created_at, OUTBOX.c.identity)
            .limit(min(limit, 100))
        ).scalars()
        return tuple(OutboxRecord(**cast(dict[str, Any], json.loads(body))) for body in payloads)

    def mark_published(self, organization_id: str, event_id: str) -> None:
        current = self._session.execute(
            select(OUTBOX.c.safe_payload).where(
                OUTBOX.c.organization_id == organization_id,
                OUTBOX.c.identity == event_id,
            )
        ).scalar_one_or_none()
        if current is None:
            raise KeyError(event_id)
        record = OutboxRecord(**cast(dict[str, Any], json.loads(current)))
        published = replace(record, state="PUBLISHED", revision=record.revision + 1)
        self._session.execute(
            update(OUTBOX)
            .where(OUTBOX.c.organization_id == organization_id, OUTBOX.c.identity == event_id)
            .values(
                state="PUBLISHED",
                revision=published.revision,
                safe_payload=_payload(published),
            )
        )


__all__ = ["InMemoryMessagingRepository", "OutboxRecord", "SqlMessagingRepository"]
