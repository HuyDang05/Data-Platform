"""Tenant-scoped durable normalization persistence ports."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession
from data_platform.layer2.cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationCheckpointV1,
)


@dataclass(frozen=True, slots=True)
class CommandReceipt:
    organization_id: str
    command_id: UUID
    command_digest: str
    session_id: UUID
    delivery_count: int = 1


@dataclass(frozen=True, slots=True)
class UnitReceipt:
    organization_id: str
    session_id: UUID
    unit_id: str
    position: int
    content_key: str
    content_checksum: str
    lineage_root: str
    observation_root: str


class NormalizationStore(Protocol):
    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None: ...
    def add_command(self, receipt: CommandReceipt) -> None: ...
    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt: ...
    def get_session(
        self, organization_id: str, session_id: UUID
    ) -> NormalizationSession | None: ...
    def get_session_by_effect(
        self, organization_id: str, effect_key: str
    ) -> NormalizationSession | None: ...
    def add_session(self, session: NormalizationSession) -> None: ...
    def save_session(self, session: NormalizationSession, *, expected_revision: int) -> None: ...
    def commit_unit(
        self,
        receipt: UnitReceipt,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        *,
        expected_revision: int,
    ) -> None: ...
    def seal_batch(
        self,
        reference: NormalizationBatchReferenceV1,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        status: bytes,
        *,
        expected_revision: int,
    ) -> None: ...
    def get_batch(
        self, organization_id: str, batch_id: UUID
    ) -> NormalizationBatchReferenceV1 | None: ...
    def read_page(
        self, request: NormalizationBatchReadRequestV1
    ) -> NormalizationBatchPageV1 | None: ...


class NormalizationUnitOfWork(Protocol):
    store: NormalizationStore

    def __enter__(self) -> "NormalizationUnitOfWork": ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> NormalizationUnitOfWork: ...


__all__ = [
    "CommandReceipt",
    "NormalizationStore",
    "NormalizationUnitOfWork",
    "UnitOfWorkFactory",
    "UnitReceipt",
]
