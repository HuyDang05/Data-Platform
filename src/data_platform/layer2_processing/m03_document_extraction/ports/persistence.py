"""Tenant-scoped persistence and atomic M03 commit ports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer2_processing.m03_document_extraction.domain import (
    CompleteDocument,
    ExtractionCheckpoint,
    ExtractionSession,
    ParserUnitReceipt,
    RawFileReceipt,
)


@dataclass(frozen=True, slots=True)
class CommandReceipt:
    organization_id: str
    command_id: UUID
    command_digest: str
    semantic_effect_key: str
    session_id: UUID
    delivery_count: int
    accepted_at: datetime


class ExtractionStore(Protocol):
    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None: ...
    def add_command(self, receipt: CommandReceipt) -> None: ...
    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt: ...
    def get_session(self, organization_id: str, session_id: UUID) -> ExtractionSession | None: ...
    def get_session_by_effect(
        self, organization_id: str, semantic_effect_key: str
    ) -> ExtractionSession | None: ...
    def add_session(self, session: ExtractionSession) -> None: ...
    def save_session(self, session: ExtractionSession, *, expected_revision: int) -> None: ...
    def get_raw(self, organization_id: str, session_id: UUID) -> RawFileReceipt | None: ...
    def get_checkpoint(
        self, organization_id: str, session_id: UUID
    ) -> ExtractionCheckpoint | None: ...
    def get_unit(self, organization_id: str, unit_id: str) -> ParserUnitReceipt | None: ...
    def list_units(
        self, organization_id: str, session_id: UUID
    ) -> tuple[ParserUnitReceipt, ...]: ...
    def get_document(
        self, organization_id: str, document_version_id: str
    ) -> CompleteDocument | None: ...
    def commit_raw(
        self,
        session: ExtractionSession,
        raw: RawFileReceipt,
        checkpoint: ExtractionCheckpoint,
        *,
        expected_revision: int,
    ) -> None: ...
    def commit_unit(
        self,
        session: ExtractionSession,
        unit: ParserUnitReceipt,
        checkpoint: ExtractionCheckpoint,
        *,
        expected_revision: int,
    ) -> None: ...
    def seal_document(
        self,
        session: ExtractionSession,
        document: CompleteDocument,
        checkpoint: ExtractionCheckpoint,
        status_payload: bytes,
        *,
        expected_revision: int,
    ) -> None: ...


class ExtractionUnitOfWork(Protocol):
    store: ExtractionStore

    def __enter__(self) -> ExtractionUnitOfWork: ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> ExtractionUnitOfWork: ...


__all__ = [
    "CommandReceipt",
    "ExtractionStore",
    "ExtractionUnitOfWork",
    "UnitOfWorkFactory",
]
