"""Tenant-first SQL repositories with revision/fence compare-and-swap."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m03_document_extraction.domain import (
    CompleteDocument,
    ExtractionCheckpoint,
    ExtractionSession,
    ParserUnitReceipt,
    RawFileReceipt,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.ports import CommandReceipt

from .models import (
    CheckpointRow,
    CommandInboxRow,
    DocumentVersionRow,
    ExtractionSessionRow,
    RawFileReceiptRow,
    RootRow,
    StatusOutboxRow,
    UnitReceiptRow,
)


class SqlExtractionStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        row = self._session.get(CommandInboxRow, (organization_id, command_id))
        if row is None:
            return None
        return CommandReceipt(
            organization_id=row.organization_id,
            command_id=row.command_id,
            command_digest=row.command_digest,
            semantic_effect_key=row.semantic_effect_key,
            session_id=row.session_id,
            delivery_count=row.delivery_count,
            accepted_at=row.accepted_at,
        )

    def add_command(self, receipt: CommandReceipt) -> None:
        self._session.add(CommandInboxRow(**asdict(receipt)))

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        updated = replace(receipt, delivery_count=receipt.delivery_count + 1)
        self._session.execute(
            update(CommandInboxRow)
            .where(
                CommandInboxRow.organization_id == receipt.organization_id,
                CommandInboxRow.command_id == receipt.command_id,
                CommandInboxRow.command_digest == receipt.command_digest,
            )
            .values(delivery_count=updated.delivery_count)
        )
        return updated

    @staticmethod
    def _session_domain(row: ExtractionSessionRow) -> ExtractionSession:
        return ExtractionSession(
            session_id=row.session_id,
            organization_id=row.organization_id,
            semantic_effect_key=row.semantic_effect_key,
            state=row.state,  # type: ignore[arg-type]
            revision=row.revision,
            fencing_token=row.fencing_token,
            attempt=row.attempt,
            max_attempts=row.max_attempts,
            deadline_at=row.deadline_at,
            checkpoint_reference_id=row.checkpoint_reference_id,
        )

    def get_session(self, organization_id: str, session_id: UUID) -> ExtractionSession | None:
        row = self._session.get(ExtractionSessionRow, (organization_id, session_id))
        return None if row is None else self._session_domain(row)

    def get_session_by_effect(
        self, organization_id: str, semantic_effect_key: str
    ) -> ExtractionSession | None:
        row = self._session.scalar(
            select(ExtractionSessionRow).where(
                ExtractionSessionRow.organization_id == organization_id,
                ExtractionSessionRow.semantic_effect_key == semantic_effect_key,
            )
        )
        return None if row is None else self._session_domain(row)

    def add_session(self, session: ExtractionSession) -> None:
        self._session.add(
            ExtractionSessionRow(
                organization_id=session.organization_id,
                session_id=session.session_id,
                semantic_effect_key=session.semantic_effect_key,
                state=session.state,
                revision=session.revision,
                fencing_token=session.fencing_token,
                attempt=session.attempt,
                max_attempts=session.max_attempts,
                deadline_at=session.deadline_at,
                checkpoint_reference_id=session.checkpoint_reference_id,
            )
        )

    def save_session(self, session: ExtractionSession, *, expected_revision: int) -> None:
        result = self._session.execute(
            update(ExtractionSessionRow)
            .where(
                ExtractionSessionRow.organization_id == session.organization_id,
                ExtractionSessionRow.session_id == session.session_id,
                ExtractionSessionRow.revision == expected_revision,
                ExtractionSessionRow.fencing_token == session.fencing_token,
            )
            .values(
                state=session.state,
                revision=session.revision,
                attempt=session.attempt,
                checkpoint_reference_id=session.checkpoint_reference_id,
            )
        )
        if result.rowcount != 1:  # type: ignore[attr-defined]
            raise ValueError("stale M03 session revision or fence")

    def get_raw(self, organization_id: str, session_id: UUID) -> RawFileReceipt | None:
        row = self._session.get(RawFileReceiptRow, (organization_id, session_id))
        if row is None:
            return None
        return RawFileReceipt(
            immutable_binding_digest=row.immutable_binding_digest,
            expected_size=row.expected_size,
            next_offset=row.next_offset,
            sealed_sha256=row.sealed_sha256,
        )

    def get_unit(self, organization_id: str, unit_id: str) -> ParserUnitReceipt | None:
        row = self._session.get(UnitReceiptRow, (organization_id, unit_id))
        if row is None:
            return None
        return ParserUnitReceipt(
            unit_id=row.unit_id,
            sequence=row.sequence,
            first_reading_order=row.first_reading_order,
            last_reading_order=row.last_reading_order,
            element_count=row.element_count,
            checksum=row.checksum,
        )

    def list_units(self, organization_id: str, session_id: UUID) -> tuple[ParserUnitReceipt, ...]:
        rows = self._session.scalars(
            select(UnitReceiptRow)
            .where(
                UnitReceiptRow.organization_id == organization_id,
                UnitReceiptRow.session_id == session_id,
            )
            .order_by(UnitReceiptRow.sequence)
        ).all()
        return tuple(
            ParserUnitReceipt(
                unit_id=row.unit_id,
                sequence=row.sequence,
                first_reading_order=row.first_reading_order,
                last_reading_order=row.last_reading_order,
                element_count=row.element_count,
                checksum=row.checksum,
            )
            for row in rows
        )

    def get_checkpoint(self, organization_id: str, session_id: UUID) -> ExtractionCheckpoint | None:
        row = self._session.scalar(
            select(CheckpointRow)
            .where(
                CheckpointRow.organization_id == organization_id,
                CheckpointRow.session_id == session_id,
            )
            .order_by(CheckpointRow.sequence.desc())
            .limit(1)
        )
        if row is None:
            return None
        from data_platform.layer2_processing.m03_document_extraction.domain import (
            CheckpointPosition,
        )

        return ExtractionCheckpoint(
            reference_id=row.checkpoint_reference_id,
            sequence=row.sequence,
            prior_reference_id=row.prior_checkpoint_reference_id,
            source_binding_digest=row.source_binding_digest,
            raw_file_identity_digest=row.raw_file_identity_digest,
            parser_policy_digest=row.parser_policy_digest,
            phase=row.phase,  # type: ignore[arg-type]
            position=CheckpointPosition(
                kind=row.position_kind,  # type: ignore[arg-type]
                primary=row.position_primary,
                secondary=row.position_secondary,
            ),
            unit_batch_id=row.unit_batch_id,
        )

    def get_document(
        self, organization_id: str, document_version_id: str
    ) -> CompleteDocument | None:
        del organization_id, document_version_id
        return None

    def _add_checkpoint(
        self, organization_id: str, session_id: UUID, checkpoint: ExtractionCheckpoint
    ) -> None:
        checksum = hashlib.sha256(canonical_json(asdict(checkpoint))).hexdigest()
        existing = self._session.get(CheckpointRow, (organization_id, checkpoint.reference_id))
        if existing is not None:
            if existing.checksum != checksum:
                raise ValueError("M03 checkpoint identity collision")
            return
        self._session.add(
            CheckpointRow(
                organization_id=organization_id,
                checkpoint_reference_id=checkpoint.reference_id,
                session_id=session_id,
                sequence=checkpoint.sequence,
                prior_checkpoint_reference_id=checkpoint.prior_reference_id,
                source_binding_digest=checkpoint.source_binding_digest,
                raw_file_identity_digest=checkpoint.raw_file_identity_digest,
                parser_policy_digest=checkpoint.parser_policy_digest,
                phase=checkpoint.phase,
                position_kind=checkpoint.position.kind,
                position_primary=checkpoint.position.primary,
                position_secondary=checkpoint.position.secondary,
                unit_batch_id=checkpoint.unit_batch_id,
                checksum=checksum,
                committed_at=datetime.now(UTC),
            )
        )

    def commit_raw(
        self,
        session: ExtractionSession,
        raw: RawFileReceipt,
        checkpoint: ExtractionCheckpoint,
        *,
        expected_revision: int,
    ) -> None:
        self.save_session(session, expected_revision=expected_revision)
        self._session.add(
            RawFileReceiptRow(
                organization_id=session.organization_id,
                session_id=session.session_id,
                immutable_binding_digest=raw.immutable_binding_digest,
                expected_size=raw.expected_size,
                next_offset=raw.next_offset,
                range_chain_checksum=hashlib.sha256(
                    canonical_json(raw.range_checksums)
                ).hexdigest(),
                sealed_sha256=raw.sealed_sha256,
                content_key=f"raw/{raw.immutable_binding_digest}",
            )
        )
        self._add_checkpoint(session.organization_id, session.session_id, checkpoint)

    def commit_unit(
        self,
        session: ExtractionSession,
        unit: ParserUnitReceipt,
        checkpoint: ExtractionCheckpoint,
        *,
        expected_revision: int,
    ) -> None:
        self.save_session(session, expected_revision=expected_revision)
        self._session.add(
            UnitReceiptRow(
                organization_id=session.organization_id,
                unit_id=unit.unit_id,
                session_id=session.session_id,
                sequence=unit.sequence,
                first_reading_order=unit.first_reading_order,
                last_reading_order=unit.last_reading_order,
                element_count=unit.element_count,
                checksum=unit.checksum,
                content_key=f"unit/{unit.unit_id}",
            )
        )
        self._add_checkpoint(session.organization_id, session.session_id, checkpoint)

    def seal_document(
        self,
        session: ExtractionSession,
        document: CompleteDocument,
        checkpoint: ExtractionCheckpoint,
        status_payload: bytes,
        *,
        expected_revision: int,
    ) -> None:
        self.save_session(session, expected_revision=expected_revision)
        now = datetime.now(UTC)
        existing_document = self._session.get(
            DocumentVersionRow,
            (session.organization_id, document.document_version_id),
        )
        if existing_document is None:
            self._session.add(
                DocumentVersionRow(
                    organization_id=session.organization_id,
                    document_version_id=document.document_version_id,
                    session_id=session.session_id,
                    raw_file_sha256=document.raw_file_sha256,
                    parser_policy_digest=document.parser_policy_digest,
                    output_checksum=document.output_checksum,
                    root_checksum=document.root_checksum,
                    element_count=len(document.elements),
                    completeness=document.completeness,
                    sealed_at=now,
                )
            )
        # A replay may produce a run-scoped output/root checksum for the same
        # immutable raw file and parser policy. Keep the first document-version
        # projection and seal the replay's root/status independently below.
        elif (
            existing_document.raw_file_sha256 != document.raw_file_sha256
            or existing_document.parser_policy_digest != document.parser_policy_digest
        ):
            raise ValueError("M03 document version identity collision")

        canonical_size = len(canonical_json(document))
        existing_root = self._session.get(
            RootRow, (session.organization_id, document.root_checksum)
        )
        if existing_root is None:
            self._session.add(
                RootRow(
                    organization_id=session.organization_id,
                    root_checksum=document.root_checksum,
                    document_version_id=document.document_version_id,
                    content_key=f"root/{document.root_checksum}",
                    canonical_size_bytes=canonical_size,
                    sealed=True,
                )
            )
        elif (
            existing_root.document_version_id != document.document_version_id
            or existing_root.canonical_size_bytes != canonical_size
            or not existing_root.sealed
        ):
            raise ValueError("M03 sealed root identity collision")

        payload = json.loads(status_payload)
        status_id = UUID(payload["status_id"])
        payload_digest = hashlib.sha256(status_payload).hexdigest()
        existing_status = self._session.get(StatusOutboxRow, (session.organization_id, status_id))
        if existing_status is None:
            self._session.add(
                StatusOutboxRow(
                    organization_id=session.organization_id,
                    status_id=status_id,
                    command_id=UUID(payload["command_id"]),
                    payload=status_payload,
                    payload_digest=payload_digest,
                    state="PENDING",
                    attempts=0,
                    next_attempt_at=now,
                )
            )
        elif existing_status.payload_digest != payload_digest:
            raise ValueError("M03 status identity collision")
        self._add_checkpoint(session.organization_id, session.session_id, checkpoint)


__all__ = ["SqlExtractionStore"]
