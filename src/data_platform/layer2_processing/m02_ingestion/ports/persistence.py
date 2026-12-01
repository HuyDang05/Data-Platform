"""Tenant-scoped persistence and atomic commit ports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer2_processing.m02_ingestion.domain import (
    BatchReceipt,
    Checkpoint,
    CollectionRoot,
    DriftObservation,
    IngestionSession,
    RecordIndex,
    SourceBinding,
)
from data_platform.layer2_processing.m02_ingestion.domain.observations import (
    ReadObservation,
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


class IngestionStore(Protocol):
    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None: ...
    def add_command(self, receipt: CommandReceipt) -> None: ...
    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt: ...
    def get_session(self, organization_id: str, session_id: UUID) -> IngestionSession | None: ...
    def get_session_by_effect(
        self, organization_id: str, effect_key: str, binding: str
    ) -> IngestionSession | None: ...
    def add_session(self, session: IngestionSession, binding: SourceBinding) -> None: ...
    def save_session(self, session: IngestionSession, *, expected_revision: int) -> None: ...
    def get_binding(self, organization_id: str, session_id: UUID) -> SourceBinding | None: ...
    def get_batch_by_semantic_key(
        self, organization_id: str, semantic_key: str
    ) -> BatchReceipt | None: ...
    def get_batch_by_artifact(
        self, organization_id: str, artifact_id: UUID
    ) -> BatchReceipt | None: ...
    def list_batches(self, organization_id: str, session_id: UUID) -> tuple[BatchReceipt, ...]: ...
    def get_collection_by_session(
        self, organization_id: str, session_id: UUID
    ) -> CollectionRoot | None: ...
    def get_collection_by_artifact(
        self, organization_id: str, root_reference_id: UUID
    ) -> CollectionRoot | None: ...
    def seal_collection(self, root: CollectionRoot, pages: tuple[BatchReceipt, ...]) -> None: ...
    def get_checkpoint(self, organization_id: str, session_id: UUID) -> Checkpoint | None: ...
    def get_checkpoint_for_batch(
        self, organization_id: str, batch_reference_id: UUID
    ) -> Checkpoint | None: ...
    def commit_batch(
        self,
        session: IngestionSession,
        receipt: BatchReceipt,
        indexes: tuple[RecordIndex, ...],
        checkpoint: Checkpoint,
        read_observation: ReadObservation,
        drift: tuple[DriftObservation, ...],
        status_payload: bytes,
        *,
        expected_revision: int,
    ) -> None: ...


class IngestionUnitOfWork(Protocol):
    store: IngestionStore

    def __enter__(self) -> IngestionUnitOfWork: ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> IngestionUnitOfWork: ...


__all__ = ["CommandReceipt", "IngestionStore", "IngestionUnitOfWork", "UnitOfWorkFactory"]
