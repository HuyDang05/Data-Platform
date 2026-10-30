"""Append-only in-memory and SQL implementations of M04 repositories."""

from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from threading import RLock
from typing import Any, cast
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession
from data_platform.layer2.cleaning_normalization.ports import CommandReceipt, UnitReceipt
from data_platform.layer2.cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationCheckpointV1,
)

from .models import (
    BATCH_PAGES,
    BATCH_RECEIPTS,
    CHECKPOINTS,
    COMMAND_INBOX,
    SESSIONS,
    STATUS_OUTBOX,
    UNIT_RECEIPTS,
)

_COMMAND = TypeAdapter(CommandReceipt)
_SESSION = TypeAdapter(NormalizationSession)
_UNIT = TypeAdapter(UnitReceipt)
_CHECKPOINT = TypeAdapter(NormalizationCheckpointV1)
_BATCH = TypeAdapter(NormalizationBatchReferenceV1)
_PAGE = TypeAdapter(NormalizationBatchPageV1)


def _payload(adapter: TypeAdapter[Any], value: object) -> bytes:
    return adapter.dump_json(value)


def _restore(adapter: TypeAdapter[Any], value: bytes | None) -> Any:
    if value is None:
        raise ValueError("L2-M04-DURABLE-PAYLOAD-MISSING")
    return adapter.validate_json(value)


def _metadata(
    organization_id: str,
    identity: str,
    payload: bytes,
    *,
    session_id: UUID | None = None,
    state: str = "ACTIVE",
    revision: int = 0,
) -> dict[str, object]:
    return {
        "organization_id": organization_id,
        "identity": identity,
        "session_id": str(session_id) if session_id else None,
        "state": state,
        "checksum": sha256(payload).hexdigest(),
        "revision": revision,
        "created_at": datetime.now(UTC),
        "safe_payload": payload,
    }


class InMemoryNormalizationStore:
    def __init__(self) -> None:
        self._lock = RLock()
        self.commands: dict[tuple[str, UUID], CommandReceipt] = {}
        self.sessions: dict[tuple[str, UUID], NormalizationSession] = {}
        self.effect_sessions: dict[tuple[str, str], UUID] = {}
        self.units: dict[tuple[str, str], UnitReceipt] = {}
        self.checkpoints: dict[tuple[str, UUID], NormalizationCheckpointV1] = {}
        self.batches: dict[tuple[str, UUID], NormalizationBatchReferenceV1] = {}
        self.pages: dict[tuple[str, UUID, str | None], NormalizationBatchPageV1] = {}
        self.status_outbox: list[bytes] = []

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        return self.commands.get((organization_id, command_id))

    def add_command(self, receipt: CommandReceipt) -> None:
        with self._lock:
            key = (receipt.organization_id, receipt.command_id)
            if key in self.commands:
                raise ValueError("command already exists")
            self.commands[key] = receipt

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        with self._lock:
            updated = replace(receipt, delivery_count=receipt.delivery_count + 1)
            self.commands[(receipt.organization_id, receipt.command_id)] = updated
            return updated

    def get_session(self, organization_id: str, session_id: UUID) -> NormalizationSession | None:
        return self.sessions.get((organization_id, session_id))

    def get_session_by_effect(
        self, organization_id: str, effect_key: str
    ) -> NormalizationSession | None:
        session_id = self.effect_sessions.get((organization_id, effect_key))
        return None if session_id is None else self.get_session(organization_id, session_id)

    def add_session(self, session: NormalizationSession) -> None:
        with self._lock:
            effect_key = (session.organization_id, session.semantic_effect_key)
            if effect_key in self.effect_sessions:
                raise ValueError("semantic effect already exists")
            self.sessions[(session.organization_id, session.session_id)] = session
            self.effect_sessions[effect_key] = session.session_id

    def save_session(self, session: NormalizationSession, *, expected_revision: int) -> None:
        with self._lock:
            current = self.get_session(session.organization_id, session.session_id)
            if current is None or current.revision != expected_revision:
                raise ValueError("stale session revision")
            self.sessions[(session.organization_id, session.session_id)] = session

    def commit_unit(
        self,
        receipt: UnitReceipt,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        *,
        expected_revision: int,
    ) -> None:
        with self._lock:
            current = self.get_session(session.organization_id, session.session_id)
            if current is None or current.revision != expected_revision:
                raise ValueError("stale session revision")
            unit_key = (receipt.organization_id, receipt.unit_id)
            existing = self.units.get(unit_key)
            if existing is not None and existing != receipt:
                raise ValueError("unit receipt collision")
            self.units[unit_key] = receipt
            self.checkpoints[(checkpoint.organization_id, checkpoint.checkpoint_id)] = checkpoint
            self.sessions[(session.organization_id, session.session_id)] = session

    def seal_batch(
        self,
        reference: NormalizationBatchReferenceV1,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        status: bytes,
        *,
        expected_revision: int,
    ) -> None:
        with self._lock:
            current = self.get_session(session.organization_id, session.session_id)
            if current is None or current.revision != expected_revision:
                raise ValueError("stale session revision")
            key = (reference.organization_id, reference.batch_id)
            existing = self.batches.get(key)
            if existing is not None and existing != reference:
                raise ValueError("batch identity collision")
            self.batches[key] = reference
            self.checkpoints[(checkpoint.organization_id, checkpoint.checkpoint_id)] = checkpoint
            self.sessions[(session.organization_id, session.session_id)] = session
            self.status_outbox.append(status)

    def put_page(self, page: NormalizationBatchPageV1, *, cursor: str | None = None) -> None:
        if (page.organization_id, page.batch_id) not in self.batches:
            raise ValueError("cannot expose page before terminal batch seal")
        self.pages[(page.organization_id, page.batch_id, cursor)] = page

    def get_batch(
        self, organization_id: str, batch_id: UUID
    ) -> NormalizationBatchReferenceV1 | None:
        return self.batches.get((organization_id, batch_id))

    def read_page(
        self, request: NormalizationBatchReadRequestV1
    ) -> NormalizationBatchPageV1 | None:
        batch = self.batches.get((request.organization_id, request.batch_id))
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        return self.pages.get((request.organization_id, request.batch_id, request.cursor))


class SqlNormalizationStore:
    """Organization-scoped durable metadata; large normalized content stays in content storage."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def _row(self, table: Any, organization_id: str, identity: str) -> Any | None:
        return (
            self._session.execute(
                select(table).where(
                    table.c.organization_id == organization_id,
                    table.c.identity == identity,
                )
            )
            .mappings()
            .one_or_none()
        )

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        row = self._row(COMMAND_INBOX, organization_id, str(command_id))
        return None if row is None else cast(CommandReceipt, _restore(_COMMAND, row.safe_payload))

    def add_command(self, receipt: CommandReceipt) -> None:
        if self.get_command(receipt.organization_id, receipt.command_id) is not None:
            raise ValueError("command already exists")
        body = _payload(_COMMAND, receipt)
        self._session.execute(
            insert(COMMAND_INBOX).values(
                **_metadata(
                    receipt.organization_id,
                    str(receipt.command_id),
                    body,
                    session_id=receipt.session_id,
                    revision=receipt.delivery_count,
                )
            )
        )

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        changed = replace(receipt, delivery_count=receipt.delivery_count + 1)
        body = _payload(_COMMAND, changed)
        result: Any = self._session.execute(
            update(COMMAND_INBOX)
            .where(
                COMMAND_INBOX.c.organization_id == receipt.organization_id,
                COMMAND_INBOX.c.identity == str(receipt.command_id),
            )
            .values(
                safe_payload=body,
                checksum=sha256(body).hexdigest(),
                revision=changed.delivery_count,
            )
        )
        if result.rowcount != 1:
            raise ValueError("command receipt is missing")
        return changed

    def get_session(self, organization_id: str, session_id: UUID) -> NormalizationSession | None:
        row = self._row(SESSIONS, organization_id, str(session_id))
        return (
            None
            if row is None
            else cast(NormalizationSession, _restore(_SESSION, row.safe_payload))
        )

    def get_session_by_effect(
        self, organization_id: str, effect_key: str
    ) -> NormalizationSession | None:
        row = (
            self._session.execute(
                select(SESSIONS).where(
                    SESSIONS.c.organization_id == organization_id,
                    SESSIONS.c.semantic_effect_key == effect_key,
                )
            )
            .mappings()
            .one_or_none()
        )
        return (
            None
            if row is None
            else cast(NormalizationSession, _restore(_SESSION, row.safe_payload))
        )

    def add_session(self, session: NormalizationSession) -> None:
        if self.get_session_by_effect(session.organization_id, session.semantic_effect_key):
            raise ValueError("semantic effect already exists")
        body = _payload(_SESSION, session)
        values = _metadata(
            session.organization_id,
            str(session.session_id),
            body,
            session_id=session.session_id,
            state=session.state.value,
            revision=session.revision,
        )
        values["semantic_effect_key"] = session.semantic_effect_key
        self._session.execute(insert(SESSIONS).values(**values))

    def save_session(self, session: NormalizationSession, *, expected_revision: int) -> None:
        body = _payload(_SESSION, session)
        result: Any = self._session.execute(
            update(SESSIONS)
            .where(
                SESSIONS.c.organization_id == session.organization_id,
                SESSIONS.c.identity == str(session.session_id),
                SESSIONS.c.revision == expected_revision,
            )
            .values(
                state=session.state.value,
                revision=session.revision,
                checksum=sha256(body).hexdigest(),
                safe_payload=body,
            )
        )
        if result.rowcount != 1:
            raise ValueError("stale session revision")

    def commit_unit(
        self,
        receipt: UnitReceipt,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        *,
        expected_revision: int,
    ) -> None:
        existing = self._row(UNIT_RECEIPTS, receipt.organization_id, receipt.unit_id)
        if existing is not None:
            prior = cast(UnitReceipt, _restore(_UNIT, existing.safe_payload))
            if prior != receipt:
                raise ValueError("unit receipt collision")
        else:
            body = _payload(_UNIT, receipt)
            self._session.execute(
                insert(UNIT_RECEIPTS).values(
                    **_metadata(
                        receipt.organization_id,
                        receipt.unit_id,
                        body,
                        session_id=receipt.session_id,
                    )
                )
            )
        self._put_checkpoint(checkpoint, session.session_id)
        self.save_session(session, expected_revision=expected_revision)

    def _put_checkpoint(self, checkpoint: NormalizationCheckpointV1, session_id: UUID) -> None:
        body = _payload(_CHECKPOINT, checkpoint)
        existing = self._row(CHECKPOINTS, checkpoint.organization_id, str(checkpoint.checkpoint_id))
        if existing is None:
            self._session.execute(
                insert(CHECKPOINTS).values(
                    **_metadata(
                        checkpoint.organization_id,
                        str(checkpoint.checkpoint_id),
                        body,
                        session_id=session_id,
                        state=checkpoint.checkpoint_kind.value,
                        revision=checkpoint.revision,
                    )
                )
            )
        elif existing.checksum != sha256(body).hexdigest():
            raise ValueError("checkpoint identity collision")

    def seal_batch(
        self,
        reference: NormalizationBatchReferenceV1,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        status: bytes,
        *,
        expected_revision: int,
    ) -> None:
        existing = self.get_batch(reference.organization_id, reference.batch_id)
        if existing is not None and existing != reference:
            raise ValueError("batch identity collision")
        if existing is None:
            body = _payload(_BATCH, reference)
            self._session.execute(
                insert(BATCH_RECEIPTS).values(
                    **_metadata(
                        reference.organization_id,
                        str(reference.batch_id),
                        body,
                        session_id=session.session_id,
                        state="SEALED",
                    )
                )
            )
        self._put_checkpoint(checkpoint, session.session_id)
        self.save_session(session, expected_revision=expected_revision)
        self._session.execute(
            insert(STATUS_OUTBOX).values(
                **_metadata(
                    reference.organization_id,
                    f"{reference.batch_id}:status",
                    status,
                    session_id=session.session_id,
                    state="PENDING",
                )
            )
        )

    def put_page(self, page: NormalizationBatchPageV1, *, cursor: str | None = None) -> None:
        if self.get_batch(page.organization_id, page.batch_id) is None:
            raise ValueError("cannot expose page before terminal batch seal")
        identity = f"{page.batch_id}:{cursor or 'ROOT'}"
        body = _payload(_PAGE, page)
        self._session.execute(
            delete(BATCH_PAGES).where(
                BATCH_PAGES.c.organization_id == page.organization_id,
                BATCH_PAGES.c.identity == identity,
            )
        )
        self._session.execute(
            insert(BATCH_PAGES).values(
                **_metadata(page.organization_id, identity, body, state="SEALED")
            )
        )

    def get_batch(
        self, organization_id: str, batch_id: UUID
    ) -> NormalizationBatchReferenceV1 | None:
        row = self._row(BATCH_RECEIPTS, organization_id, str(batch_id))
        return (
            None
            if row is None
            else cast(NormalizationBatchReferenceV1, _restore(_BATCH, row.safe_payload))
        )

    def read_page(
        self, request: NormalizationBatchReadRequestV1
    ) -> NormalizationBatchPageV1 | None:
        batch = self.get_batch(request.organization_id, request.batch_id)
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        identity = f"{request.batch_id}:{request.cursor or 'ROOT'}"
        row = self._row(BATCH_PAGES, request.organization_id, identity)
        return (
            None
            if row is None
            else cast(NormalizationBatchPageV1, _restore(_PAGE, row.safe_payload))
        )


__all__ = ["InMemoryNormalizationStore", "SqlNormalizationStore"]
