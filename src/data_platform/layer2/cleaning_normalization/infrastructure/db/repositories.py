"""Append-only in-memory reference implementation of M04 repositories."""

from dataclasses import replace
from threading import RLock
from uuid import UUID

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession
from data_platform.layer2.cleaning_normalization.ports import CommandReceipt, UnitReceipt
from data_platform.layer2.cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationCheckpointV1,
)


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


__all__ = ["InMemoryNormalizationStore"]
