"""Tenant-scoped durable normalization persistence ports."""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.domain import NormalizationSession
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    LineageEdgeV1,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationCheckpointV1,
    TransformationEventV1,
    ValidationObservationV1,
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


@dataclass(frozen=True, slots=True)
class NormalizationEvidence:
    """Append-only, checksum-addressed evidence emitted by a bounded unit."""

    organization_id: str
    session_id: UUID
    run_id: UUID
    source_id: str
    asset_id: str
    events: tuple[TransformationEventV1, ...] = ()
    edges: tuple[LineageEdgeV1, ...] = ()
    observations: tuple[ValidationObservationV1, ...] = ()
    duplicate_groups: tuple["DuplicateEvidence", ...] = ()
    rejected_records: tuple["RejectedRecordEvidence", ...] = ()


@dataclass(frozen=True, slots=True)
class DuplicateEvidence:
    group_id: str
    member_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OutputVersionReceipt:
    organization_id: str
    lineage_key: str
    output_id: str
    output_version: int
    policy_binding_digest: str
    output_checksum: str
    predecessor_output_id: str | None = None


@dataclass(frozen=True, slots=True)
class RejectedRecordEvidence:
    record_id: str
    reason_codes: tuple[str, ...]
    evidence_checksum: str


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

    def get_batches(
        self, organization_id: str, batch_ids: tuple[UUID, ...]
    ) -> dict[UUID, NormalizationBatchReferenceV1]: ...

    def read_page(
        self, request: NormalizationBatchReadRequestV1
    ) -> NormalizationBatchPageV1 | None: ...
    def put_evidence(self, evidence: NormalizationEvidence) -> None: ...
    def resolve_output_version(
        self, organization_id: str, lineage_key: str, policy_binding_digest: str
    ) -> tuple[int, str | None]: ...
    def resolve_output_versions(
        self,
        organization_id: str,
        lineage_keys: Mapping[str, str],
        policy_binding_digest: str,
    ) -> dict[str, tuple[int, str | None]]: ...
    def put_output_version(self, receipt: OutputVersionReceipt) -> None: ...
    def put_output_versions(self, receipts: Sequence[OutputVersionReceipt]) -> None: ...


class NormalizationUnitOfWork(Protocol):
    store: NormalizationStore

    def __enter__(self) -> "NormalizationUnitOfWork": ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> NormalizationUnitOfWork: ...

    def execution_lock(
        self, organization_id: str, semantic_effect_key: str
    ) -> AbstractContextManager[None]: ...


__all__ = [
    "CommandReceipt",
    "DuplicateEvidence",
    "NormalizationEvidence",
    "NormalizationStore",
    "NormalizationUnitOfWork",
    "OutputVersionReceipt",
    "RejectedRecordEvidence",
    "UnitOfWorkFactory",
    "UnitReceipt",
]
