"""In-memory checkpoint store and PostgreSQL-backed M02 repository."""

import hashlib
from dataclasses import asdict, replace
from threading import RLock
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m02_ingestion.domain import (
    AdapterBinding,
    BatchReceipt,
    Checkpoint,
    CollectionRoot,
    DriftObservation,
    IngestionSession,
    RecordIndex,
    SourceBinding,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    ConflictError,
)
from data_platform.layer2_processing.m02_ingestion.domain.observations import (
    ReadObservation,
)
from data_platform.layer2_processing.m02_ingestion.ports.persistence import (
    CommandReceipt,
)

from .models import (
    BatchReceiptRow,
    CollectionPageRow,
    CollectionRootRow,
    CommandInboxRow,
    IngestionCheckpointRow,
    IngestionSessionRow,
    RawEnvelopeIndexRow,
    ReadObservationRow,
    SchemaDriftObservationRow,
    StatusOutboxRow,
)


class InMemoryIngestionStore:
    def __init__(self) -> None:
        self.lock = RLock()
        self.commands: dict[tuple[str, UUID], CommandReceipt] = {}
        self.sessions: dict[tuple[str, UUID], IngestionSession] = {}
        self.bindings: dict[tuple[str, UUID], SourceBinding] = {}
        self.effects: dict[tuple[str, str, str], UUID] = {}
        self.batches: dict[tuple[str, UUID], BatchReceipt] = {}
        self.semantic_batches: dict[tuple[str, str], UUID] = {}
        self.collections: dict[tuple[str, UUID], CollectionRoot] = {}
        self.collection_sessions: dict[tuple[str, UUID], UUID] = {}
        self.collection_pages: dict[tuple[str, UUID], tuple[UUID, ...]] = {}
        self.checkpoints: dict[tuple[str, UUID], Checkpoint] = {}
        self.batch_checkpoints: dict[tuple[str, UUID], Checkpoint] = {}
        self.indexes: dict[tuple[str, UUID], tuple[RecordIndex, ...]] = {}
        self.read_observations: list[ReadObservation] = []
        self.drift_observations: list[DriftObservation] = []
        self.outbox: list[bytes] = []

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        return self.commands.get((organization_id, command_id))

    def add_command(self, receipt: CommandReceipt) -> None:
        key = (receipt.organization_id, receipt.command_id)
        if key in self.commands:
            raise ConflictError("L2-M02-COMMAND-ID-CONFLICT")
        self.commands[key] = receipt

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        updated = replace(receipt, delivery_count=receipt.delivery_count + 1)
        self.commands[(receipt.organization_id, receipt.command_id)] = updated
        return updated

    def get_session(self, organization_id: str, session_id: UUID) -> IngestionSession | None:
        return self.sessions.get((organization_id, session_id))

    def get_session_by_effect(
        self,
        organization_id: str,
        effect_key: str,
        binding: str,
    ) -> IngestionSession | None:
        session_id = self.effects.get((organization_id, effect_key, binding))
        return self.sessions.get((organization_id, session_id)) if session_id else None

    def add_session(self, session: IngestionSession, binding: SourceBinding) -> None:
        effect = (
            session.organization_id,
            session.semantic_effect_key,
            session.source_binding_digest,
        )
        if effect in self.effects:
            raise ConflictError()
        self.effects[effect] = session.session_id
        self.sessions[(session.organization_id, session.session_id)] = session
        self.bindings[(session.organization_id, session.session_id)] = binding

    def save_session(self, session: IngestionSession, *, expected_revision: int) -> None:
        current = self.sessions.get((session.organization_id, session.session_id))
        if current is None or current.revision != expected_revision:
            raise ConflictError("L2-M02-CONCURRENCY-CONFLICT")
        self.sessions[(session.organization_id, session.session_id)] = session

    def get_binding(self, organization_id: str, session_id: UUID) -> SourceBinding | None:
        return self.bindings.get((organization_id, session_id))

    def get_batch_by_semantic_key(
        self,
        organization_id: str,
        semantic_key: str,
    ) -> BatchReceipt | None:
        batch_id = self.semantic_batches.get((organization_id, semantic_key))
        return self.batches.get((organization_id, batch_id)) if batch_id else None

    def get_batch_by_artifact(
        self,
        organization_id: str,
        artifact_id: UUID,
    ) -> BatchReceipt | None:
        return self.batches.get((organization_id, artifact_id))

    def list_batches(self, organization_id: str, session_id: UUID) -> tuple[BatchReceipt, ...]:
        return tuple(
            sorted(
                (
                    item
                    for (tenant, _), item in self.batches.items()
                    if tenant == organization_id and item.session_id == session_id
                ),
                key=lambda item: item.sequence,
            )
        )

    def get_collection_by_session(
        self, organization_id: str, session_id: UUID
    ) -> CollectionRoot | None:
        root_id = self.collection_sessions.get((organization_id, session_id))
        return self.collections.get((organization_id, root_id)) if root_id else None

    def get_collection_by_artifact(
        self, organization_id: str, root_reference_id: UUID
    ) -> CollectionRoot | None:
        return self.collections.get((organization_id, root_reference_id))

    def seal_collection(self, root: CollectionRoot, pages: tuple[BatchReceipt, ...]) -> None:
        prior = self.get_collection_by_session(root.organization_id, root.session_id)
        if prior is not None:
            if prior != root:
                raise ConflictError("L2-M02-COLLECTION-CONFLICT")
            return
        if any(not page.visible for page in pages):
            raise ConflictError("L2-M02-COLLECTION-PAGE-NOT-VISIBLE")
        self.collections[(root.organization_id, root.root_reference_id)] = root
        self.collection_sessions[(root.organization_id, root.session_id)] = root.root_reference_id
        self.collection_pages[(root.organization_id, root.root_reference_id)] = tuple(
            page.batch_reference_id for page in pages
        )

    def get_checkpoint(self, organization_id: str, session_id: UUID) -> Checkpoint | None:
        return self.checkpoints.get((organization_id, session_id))

    def get_checkpoint_for_batch(
        self, organization_id: str, batch_reference_id: UUID
    ) -> Checkpoint | None:
        return self.batch_checkpoints.get((organization_id, batch_reference_id))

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
    ) -> None:
        with self.lock:
            current = self.sessions.get((session.organization_id, session.session_id))
            if current is None or current.revision != expected_revision:
                raise ConflictError("L2-M02-CONCURRENCY-CONFLICT")
            semantic = (receipt.organization_id, receipt.semantic_batch_key)
            prior_id = self.semantic_batches.get(semantic)
            if prior_id is not None:
                prior = self.batches[(receipt.organization_id, prior_id)]
                if prior.batch_id != receipt.batch_id:
                    raise ConflictError()
                return
            self.batches[(receipt.organization_id, receipt.batch_reference_id)] = receipt
            self.semantic_batches[semantic] = receipt.batch_reference_id
            self.indexes[(receipt.organization_id, receipt.batch_reference_id)] = indexes
            self.checkpoints[(checkpoint.organization_id, checkpoint.session_id)] = checkpoint
            self.batch_checkpoints[(checkpoint.organization_id, receipt.batch_reference_id)] = (
                checkpoint
            )
            self.read_observations.append(read_observation)
            self.drift_observations.extend(drift)
            self.outbox.append(status_payload)
            self.sessions[(session.organization_id, session.session_id)] = session


class SqlIngestionStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        row = self._session.get(CommandInboxRow, (organization_id, command_id))
        return (
            None
            if row is None
            else CommandReceipt(
                row.organization_id,
                row.command_id,
                row.command_digest,
                row.semantic_effect_key,
                row.session_id,
                row.delivery_count,
                row.accepted_at,
            )
        )

    def add_command(self, receipt: CommandReceipt) -> None:
        self._session.add(CommandInboxRow(**asdict(receipt)))

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        updated = replace(receipt, delivery_count=receipt.delivery_count + 1)
        result = self._session.execute(
            update(CommandInboxRow)
            .where(
                CommandInboxRow.organization_id == receipt.organization_id,
                CommandInboxRow.command_id == receipt.command_id,
                CommandInboxRow.command_digest == receipt.command_digest,
            )
            .values(delivery_count=updated.delivery_count)
        )
        if getattr(result, "rowcount", None) != 1:
            raise ConflictError("L2-M02-COMMAND-ID-CONFLICT")
        return updated

    def _session_domain(self, row: IngestionSessionRow) -> IngestionSession:
        return IngestionSession(
            row.organization_id,
            row.session_id,
            row.run_id,
            row.step_run_id,
            row.snapshot_id,
            row.command_id,
            row.semantic_effect_key,
            row.source_binding_digest,
            row.read_policy_version,
            row.ordering_version,
            row.bson_format_version,
            row.deadline_at,
            row.state,
            row.current_fencing_token,
            row.current_checkpoint_sequence,
            row.revision,
            row.terminal_at,
        )

    def get_session(self, organization_id: str, session_id: UUID) -> IngestionSession | None:
        row = self._session.get(IngestionSessionRow, (organization_id, session_id))
        return None if row is None else self._session_domain(row)

    def get_session_by_effect(
        self,
        organization_id: str,
        effect_key: str,
        binding: str,
    ) -> IngestionSession | None:
        row = self._session.scalar(
            select(IngestionSessionRow).where(
                IngestionSessionRow.organization_id == organization_id,
                IngestionSessionRow.semantic_effect_key == effect_key,
                IngestionSessionRow.source_binding_digest == binding,
            )
        )
        return None if row is None else self._session_domain(row)

    def add_session(self, session: IngestionSession, binding: SourceBinding) -> None:
        self._session.add(
            IngestionSessionRow(
                organization_id=session.organization_id,
                session_id=session.session_id,
                run_id=session.run_id,
                step_run_id=session.step_run_id,
                snapshot_id=session.snapshot_id,
                command_id=session.command_id,
                semantic_effect_key=session.semantic_effect_key,
                source_binding_digest=session.source_binding_digest,
                source_id=binding.source_id,
                config_version_id=binding.config_version_id,
                manifest_id=binding.manifest_id,
                manifest_version=binding.manifest_version,
                reference_id=binding.reference_id,
                asset_id=binding.asset_id,
                adapter_key=binding.adapter.key,
                adapter_version=binding.adapter.version,
                adapter_checksum=binding.adapter.checksum,
                provider_asset_id=binding.provider_asset_id,
                provider_version=binding.provider_version,
                data_kind=binding.data_kind,
                read_policy_version=session.read_policy_version,
                ordering_version=session.ordering_version,
                bson_format_version=session.bson_format_version,
                state=session.state,
                current_fencing_token=session.current_fencing_token,
                current_checkpoint_sequence=session.current_checkpoint_sequence,
                revision=session.revision,
                deadline_at=session.deadline_at,
                terminal_at=session.terminal_at,
            )
        )

    def save_session(self, session: IngestionSession, *, expected_revision: int) -> None:
        result = self._session.execute(
            update(IngestionSessionRow)
            .where(
                IngestionSessionRow.organization_id == session.organization_id,
                IngestionSessionRow.session_id == session.session_id,
                IngestionSessionRow.revision == expected_revision,
            )
            .values(
                state=session.state,
                current_fencing_token=session.current_fencing_token,
                current_checkpoint_sequence=session.current_checkpoint_sequence,
                revision=session.revision,
                terminal_at=session.terminal_at,
            )
        )
        if getattr(result, "rowcount", None) != 1:
            raise ConflictError("L2-M02-CONCURRENCY-CONFLICT")

    def get_binding(self, organization_id: str, session_id: UUID) -> SourceBinding | None:
        row = self._session.get(IngestionSessionRow, (organization_id, session_id))
        if row is None:
            return None
        return SourceBinding(
            row.organization_id,
            row.source_id,
            row.config_version_id,
            row.manifest_id,
            row.manifest_version,
            row.reference_id,
            row.asset_id,
            AdapterBinding(row.adapter_key, row.adapter_version, row.adapter_checksum),
            row.provider_asset_id,
            row.provider_version,
            row.data_kind,
        )

    def _batch_domain(self, row: BatchReceiptRow) -> BatchReceipt:
        return BatchReceipt(
            row.organization_id,
            row.batch_reference_id,
            row.session_id,
            row.sequence,
            row.semantic_batch_key,
            row.batch_id,
            row.input_cursor_digest,
            row.next_cursor_digest,
            row.content_key,
            row.content_checksum,
            row.format_version,
            row.record_count,
            row.raw_bson_bytes,
            row.canonical_bytes,
            row.source_observed_from,
            row.source_observed_to,
            row.ingested_at,
            row.state,
            row.committed_at,
        )

    def get_batch_by_semantic_key(
        self, organization_id: str, semantic_key: str
    ) -> BatchReceipt | None:
        row = self._session.scalar(
            select(BatchReceiptRow).where(
                BatchReceiptRow.organization_id == organization_id,
                BatchReceiptRow.semantic_batch_key == semantic_key,
            )
        )
        return None if row is None else self._batch_domain(row)

    def get_batch_by_artifact(self, organization_id: str, artifact_id: UUID) -> BatchReceipt | None:
        row = self._session.get(BatchReceiptRow, (organization_id, artifact_id))
        return None if row is None else self._batch_domain(row)

    def list_batches(self, organization_id: str, session_id: UUID) -> tuple[BatchReceipt, ...]:
        rows = self._session.scalars(
            select(BatchReceiptRow)
            .where(
                BatchReceiptRow.organization_id == organization_id,
                BatchReceiptRow.session_id == session_id,
            )
            .order_by(BatchReceiptRow.sequence)
        ).all()
        return tuple(self._batch_domain(row) for row in rows)

    @staticmethod
    def _collection_domain(row: CollectionRootRow) -> CollectionRoot:
        return CollectionRoot(
            organization_id=row.organization_id,
            root_reference_id=row.root_reference_id,
            session_id=row.session_id,
            root_checksum=row.root_checksum,
            page_count=row.page_count,
            total_record_count=row.total_record_count,
            total_canonical_size_bytes=row.total_canonical_size_bytes,
            first_page_sequence=row.first_page_sequence,
            last_page_sequence=row.last_page_sequence,
            source_observed_from=row.source_observed_from,
            source_observed_to=row.source_observed_to,
            terminal_checkpoint_reference_id=row.terminal_checkpoint_reference_id,
            format_version=row.format_version,
            state=row.state,
            sealed_at=row.sealed_at,
        )

    def get_collection_by_session(
        self, organization_id: str, session_id: UUID
    ) -> CollectionRoot | None:
        row = self._session.scalar(
            select(CollectionRootRow).where(
                CollectionRootRow.organization_id == organization_id,
                CollectionRootRow.session_id == session_id,
            )
        )
        return None if row is None else self._collection_domain(row)

    def get_collection_by_artifact(
        self, organization_id: str, root_reference_id: UUID
    ) -> CollectionRoot | None:
        row = self._session.get(CollectionRootRow, (organization_id, root_reference_id))
        return None if row is None else self._collection_domain(row)

    def seal_collection(self, root: CollectionRoot, pages: tuple[BatchReceipt, ...]) -> None:
        prior = self.get_collection_by_session(root.organization_id, root.session_id)
        if prior is not None:
            if prior != root:
                raise ConflictError("L2-M02-COLLECTION-CONFLICT")
            return
        self._session.add(CollectionRootRow(**asdict(root)))
        self._session.add_all(
            CollectionPageRow(
                organization_id=root.organization_id,
                root_reference_id=root.root_reference_id,
                sequence=page.sequence,
                batch_reference_id=page.batch_reference_id,
                batch_checksum=page.content_checksum,
                record_count=page.record_count,
                canonical_size_bytes=page.canonical_bytes,
            )
            for page in pages
        )

    def get_checkpoint(self, organization_id: str, session_id: UUID) -> Checkpoint | None:
        row = self._session.scalar(
            select(IngestionCheckpointRow)
            .where(
                IngestionCheckpointRow.organization_id == organization_id,
                IngestionCheckpointRow.session_id == session_id,
            )
            .order_by(IngestionCheckpointRow.sequence.desc())
            .limit(1)
        )
        return (
            None
            if row is None
            else Checkpoint(
                row.organization_id,
                row.checkpoint_reference_id,
                row.session_id,
                row.sequence,
                row.prior_checkpoint_reference_id,
                row.opaque_cursor,
                row.cursor_digest,
                row.binding_digest,
                row.batch_reference_id,
                row.is_terminal,
                row.checksum,
                row.committed_at,
            )
        )

    def get_checkpoint_for_batch(
        self, organization_id: str, batch_reference_id: UUID
    ) -> Checkpoint | None:
        row = self._session.scalar(
            select(IngestionCheckpointRow).where(
                IngestionCheckpointRow.organization_id == organization_id,
                IngestionCheckpointRow.batch_reference_id == batch_reference_id,
            )
        )
        return (
            None
            if row is None
            else Checkpoint(
                row.organization_id,
                row.checkpoint_reference_id,
                row.session_id,
                row.sequence,
                row.prior_checkpoint_reference_id,
                row.opaque_cursor,
                row.cursor_digest,
                row.binding_digest,
                row.batch_reference_id,
                row.is_terminal,
                row.checksum,
                row.committed_at,
            )
        )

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
    ) -> None:
        self.save_session(session, expected_revision=expected_revision)
        self._session.add(BatchReceiptRow(**asdict(receipt)))
        self._session.add_all(
            RawEnvelopeIndexRow(
                organization_id=receipt.organization_id,
                batch_reference_id=receipt.batch_reference_id,
                **asdict(item),
            )
            for item in indexes
        )
        self._session.add(
            IngestionCheckpointRow(
                organization_id=checkpoint.organization_id,
                checkpoint_reference_id=checkpoint.checkpoint_reference_id,
                session_id=checkpoint.session_id,
                sequence=checkpoint.sequence,
                prior_checkpoint_reference_id=checkpoint.prior_checkpoint_reference_id,
                opaque_cursor=checkpoint.cursor,
                cursor_digest=checkpoint.cursor_digest,
                binding_digest=checkpoint.binding_digest,
                batch_reference_id=checkpoint.batch_reference_id,
                is_terminal=checkpoint.is_terminal,
                checksum=checkpoint.checksum,
                committed_at=checkpoint.committed_at,
            )
        )
        self._session.add(ReadObservationRow(**asdict(read_observation)))
        self._session.add_all(
            SchemaDriftObservationRow(
                organization_id=receipt.organization_id,
                batch_reference_id=receipt.batch_reference_id,
                ordinal=ordinal,
                **asdict(item),
            )
            for ordinal, item in enumerate(drift)
        )
        status_id = uuid5(NAMESPACE_URL, f"m02:{receipt.batch_reference_id}")
        self._session.add(
            StatusOutboxRow(
                organization_id=receipt.organization_id,
                status_id=status_id,
                command_id=session.command_id,
                session_id=session.session_id,
                payload=status_payload,
                payload_digest=hashlib.sha256(status_payload).hexdigest(),
                state="PENDING",
                attempts=0,
                next_attempt_at=receipt.ingested_at,
            )
        )


__all__ = ["InMemoryIngestionStore", "SqlIngestionStore"]
