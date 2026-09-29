"""SQLAlchemy intake persistence including queued run writes."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer2.domain.outbox import (
    ENQUEUE_STRUCTURED_EXTRACTION,
    Layer2OutboxState,
    apply_layer2_outbox_transition,
    logical_outbox_key,
    retry_available_at,
)
from data_platform.layer2.domain.run_states import InboxStatus
from data_platform.layer2.domain.workflow_snapshot import reject_snapshot_mutation
from data_platform.layer2.infrastructure.db.models import (
    AccessAttemptModel,
    ArtifactManifestModel,
    BatchCheckpointModel,
    ExtractedBatchManifestModel,
    InboxEventModel,
    Layer2OutboxCommandModel,
    OutboxEventModel,
    ProcessingRunModel,
    QualityReportModel,
    StepAttemptModel,
    StepRunModel,
    WorkflowSnapshotModel,
)
from data_platform.shared.kernel.mapping import as_int

_DELIVERY_CONSTRAINT = "uq_inbox_events_delivery"
_RACE_CONSTRAINTS = frozenset(
    {
        "uq_processing_runs_semantic",
        "uq_processing_runs_tenant_id",
        "uq_workflow_snapshots_run",
        "uq_step_runs_key",
        "uq_outbox_commands_logical",
    }
)


class SqlIntakeUnitOfWork:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        event_type: str,
        schema_version: str,
        payload_sha256: str,
        correlation_id: UUID,
        processing_plan_id: UUID | None,
        processing_plan_version: int | None,
        status: InboxStatus,
    ) -> UUID:
        existing = self.get_inbox(tenant_id, event_id)
        if existing is not None:
            return UUID(str(existing["inbox_id"]))
        now = datetime.now(tz=UTC)
        inbox_id = uuid4()
        nested = self.session.begin_nested()
        try:
            self.session.add(
                InboxEventModel(
                    inbox_id=inbox_id,
                    tenant_id=tenant_id,
                    event_id=event_id,
                    event_type=event_type,
                    schema_version=schema_version,
                    payload_sha256=payload_sha256,
                    correlation_id=correlation_id,
                    processing_plan_id=processing_plan_id,
                    processing_plan_version=processing_plan_version,
                    status=status.value,
                    run_id=None,
                    error_code=None,
                    attempt_count=0,
                    received_at=now,
                    updated_at=now,
                )
            )
            self.session.flush()
            nested.commit()
            return inbox_id
        except IntegrityError as error:
            nested.rollback()
            if _constraint_name(error) not in {None, _DELIVERY_CONSTRAINT}:
                raise
            raced = self.get_inbox(tenant_id, event_id)
            if raced is None:
                raise
            return UUID(str(raced["inbox_id"]))

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self.session.scalar(
            select(ProcessingRunModel).where(
                ProcessingRunModel.tenant_id == tenant_id,
                ProcessingRunModel.run_id == run_id,
            )
        )
        return None if row is None else _run_mapping(row)

    def get_run_by_plan(
        self, tenant_id: str, plan_id: UUID, version: int
    ) -> dict[str, object] | None:
        row = self.session.scalar(
            select(ProcessingRunModel).where(
                ProcessingRunModel.tenant_id == tenant_id,
                ProcessingRunModel.processing_plan_id == plan_id,
                ProcessingRunModel.processing_plan_version == version,
            )
        )
        return None if row is None else _run_mapping(row)

    def get_inbox(self, tenant_id: str, event_id: UUID) -> dict[str, object] | None:
        row = self.session.scalar(
            select(InboxEventModel).where(
                InboxEventModel.tenant_id == tenant_id,
                InboxEventModel.event_id == event_id,
            )
        )
        if row is None:
            return None
        return {
            "inbox_id": row.inbox_id,
            "tenant_id": row.tenant_id,
            "event_id": row.event_id,
            "status": row.status,
            "run_id": row.run_id,
            "error_code": row.error_code,
            "payload_sha256": row.payload_sha256,
            "attempt_count": row.attempt_count,
        }

    def get_workflow_snapshot(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self.session.scalar(
            select(WorkflowSnapshotModel).where(
                WorkflowSnapshotModel.tenant_id == tenant_id,
                WorkflowSnapshotModel.run_id == run_id,
            )
        )
        if row is None:
            return None
        return {
            "snapshot_id": row.snapshot_id,
            "tenant_id": row.tenant_id,
            "run_id": row.run_id,
            "origin_event_id": row.origin_event_id,
            "processing_plan_id": row.processing_plan_id,
            "processing_plan_version": row.processing_plan_version,
            "plan_fingerprint": row.plan_fingerprint,
            "asset_id": row.asset_id,
            "asset_version": row.asset_version,
            "asset_type": row.asset_type,
            "route": row.route,
            "recommended_processors": list(row.recommended_processors),
            "workflow_definition_version": row.workflow_definition_version,
            "policy_version": row.policy_version,
            "correlation_id": row.correlation_id,
            "raw_reference": row.raw_reference,
            "created_at": row.created_at,
        }

    def get_step_run(self, tenant_id: str, run_id: UUID, step_key: str) -> dict[str, object] | None:
        row = self.session.scalar(
            select(StepRunModel).where(
                StepRunModel.tenant_id == tenant_id,
                StepRunModel.run_id == run_id,
                StepRunModel.step_key == step_key,
            )
        )
        if row is None:
            return None
        return {
            "step_id": row.step_id,
            "tenant_id": row.tenant_id,
            "run_id": row.run_id,
            "step_key": row.step_key,
            "status": row.status,
            "phase": row.phase,
            "attempt_count": row.attempt_count,
            "started_at": row.started_at,
            "finished_at": row.finished_at,
            "created_at": row.created_at,
        }

    def claim_pending_outbox(
        self,
        *,
        tenant_id: str,
        command_type: str,
        now: datetime,
    ) -> dict[str, object] | None:
        del command_type
        run = self.session.scalar(
            select(ProcessingRunModel).where(ProcessingRunModel.tenant_id == tenant_id)
        )
        if run is None:
            return None
        return self.claim_dispatchable_outbox(
            tenant_id=tenant_id,
            run_id=run.run_id,
            command_type=ENQUEUE_STRUCTURED_EXTRACTION,
            now=now,
            max_attempts=3,
        )

    def claim_dispatchable_outbox(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        command_type: str,
        now: datetime,
        max_attempts: int,
    ) -> dict[str, object] | None:
        row = self.session.scalar(
            select(Layer2OutboxCommandModel)
            .where(
                Layer2OutboxCommandModel.tenant_id == tenant_id,
                Layer2OutboxCommandModel.run_id == run_id,
                Layer2OutboxCommandModel.command_type == command_type,
                or_(
                    Layer2OutboxCommandModel.state == Layer2OutboxState.PENDING.value,
                    Layer2OutboxCommandModel.state == Layer2OutboxState.CLAIMED.value,
                    and_(
                        Layer2OutboxCommandModel.state == Layer2OutboxState.FAILED.value,
                        or_(
                            Layer2OutboxCommandModel.available_at.is_(None),
                            Layer2OutboxCommandModel.available_at <= now,
                        ),
                    ),
                ),
            )
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return None
        if row.state == Layer2OutboxState.FAILED.value and int(row.attempt_count) >= max_attempts:
            apply_layer2_outbox_transition(row.state, Layer2OutboxState.DEAD_LETTER.value)
            row.state = Layer2OutboxState.DEAD_LETTER.value
            row.updated_at = now
            return _outbox_mapping(row)
        if row.state != Layer2OutboxState.CLAIMED.value:
            apply_layer2_outbox_transition(row.state, Layer2OutboxState.CLAIMED.value)
            row.state = Layer2OutboxState.CLAIMED.value
            row.attempt_count = int(row.attempt_count) + 1
            row.available_at = None
            row.updated_at = now
        return _outbox_mapping(row)

    def mark_outbox_sent(self, command_id: UUID, *, now: datetime) -> dict[str, object]:
        row = self.session.get(Layer2OutboxCommandModel, command_id)
        if row is None:
            raise LookupError("outbox command was not found")
        apply_layer2_outbox_transition(row.state, Layer2OutboxState.SENT.value)
        row.state = Layer2OutboxState.SENT.value
        row.updated_at = now
        return _outbox_mapping(row)

    def mark_outbox_failed(
        self,
        command_id: UUID,
        *,
        error_code: str,
        now: datetime,
        max_attempts: int,
    ) -> dict[str, object]:
        row = self.session.get(Layer2OutboxCommandModel, command_id)
        if row is None:
            raise LookupError("outbox command was not found")
        target = (
            Layer2OutboxState.DEAD_LETTER.value
            if int(row.attempt_count) >= max_attempts
            else Layer2OutboxState.FAILED.value
        )
        apply_layer2_outbox_transition(row.state, target)
        row.state = target
        row.last_error_code = error_code
        row.available_at = (
            None
            if target == Layer2OutboxState.DEAD_LETTER.value
            else retry_available_at(now, int(row.attempt_count))
        )
        row.updated_at = now
        return _outbox_mapping(row)

    def mark_run_extracting(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        status: str,
        phase: str,
        error_code: str | None,
        now: datetime,
        dataset_disposition: str | None = None,
    ) -> None:
        row = self.session.scalar(
            select(ProcessingRunModel).where(
                ProcessingRunModel.tenant_id == tenant_id,
                ProcessingRunModel.run_id == run_id,
            )
        )
        if row is None:
            return
        row.status = status
        row.current_phase = phase
        row.error_code = error_code
        if dataset_disposition is not None:
            row.dataset_disposition = dataset_disposition
        row.optimistic_version = int(row.optimistic_version) + 1
        row.updated_at = now

    def mark_step_extracting(
        self,
        tenant_id: str,
        run_id: UUID,
        step_key: str,
        *,
        status: str,
        phase: str,
        now: datetime,
    ) -> None:
        row = self.session.scalar(
            select(StepRunModel).where(
                StepRunModel.tenant_id == tenant_id,
                StepRunModel.run_id == run_id,
                StepRunModel.step_key == step_key,
            )
        )
        if row is None:
            return
        row.status = status
        row.phase = phase
        if row.started_at is None:
            row.started_at = now
        if status in {"BLOCKED", "CHECKPOINTED", "FAILED"}:
            row.finished_at = now

    def record_access_attempt(
        self,
        *,
        access_id: UUID,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        outcome: str,
        error_code: str | None,
        duration_ms: int,
        created_at: datetime,
    ) -> None:
        self.session.add(
            AccessAttemptModel(
                access_id=access_id,
                tenant_id=tenant_id,
                run_id=run_id,
                binding_id=binding_id,
                outcome=outcome,
                error_code=error_code,
                duration_ms=duration_ms,
                created_at=created_at,
            )
        )

    def record_extracted_batch(
        self,
        *,
        batch_id: UUID,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        batch_sequence: int,
        cursor_start: str,
        cursor_end: str,
        record_count: int,
        byte_count: int,
        content_checksum: str,
        profile_version: str,
        source_snapshot_marker: str | None,
        status: str,
        created_at: datetime,
        artifact_id: UUID | None = None,
    ) -> None:
        self.session.add(
            ExtractedBatchManifestModel(
                batch_id=batch_id,
                tenant_id=tenant_id,
                run_id=run_id,
                step_id=step_id,
                batch_sequence=batch_sequence,
                cursor_start=cursor_start,
                cursor_end=cursor_end,
                record_count=record_count,
                byte_count=byte_count,
                content_checksum=content_checksum,
                profile_version=profile_version,
                source_snapshot_marker=source_snapshot_marker,
                status=status,
                created_at=created_at,
                committed_at=created_at,
                artifact_id=artifact_id,
            )
        )

    def get_batch_checkpoint(
        self, tenant_id: str, run_id: UUID, step_id: UUID
    ) -> dict[str, object] | None:
        row = self.session.scalar(
            select(BatchCheckpointModel).where(
                BatchCheckpointModel.tenant_id == tenant_id,
                BatchCheckpointModel.run_id == run_id,
                BatchCheckpointModel.step_id == step_id,
            )
        )
        if row is None:
            return None
        return {
            "checkpoint_id": row.checkpoint_id,
            "tenant_id": row.tenant_id,
            "run_id": row.run_id,
            "step_id": row.step_id,
            "last_batch_sequence": row.last_batch_sequence,
            "cursor_value": row.cursor_value,
            "artifact_ref": row.artifact_ref,
            "artifact_checksum": row.artifact_checksum,
            "record_count": row.record_count,
            "byte_count": row.byte_count,
            "source_snapshot_marker": row.source_snapshot_marker,
            "profile_version": row.profile_version,
            "updated_at": row.updated_at,
        }

    def upsert_batch_checkpoint(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        last_batch_sequence: int,
        cursor_value: str,
        artifact_ref: str | None,
        artifact_checksum: str | None,
        record_count: int,
        byte_count: int,
        source_snapshot_marker: str | None,
        profile_version: str,
        now: datetime,
    ) -> None:
        row = self.session.scalar(
            select(BatchCheckpointModel).where(
                BatchCheckpointModel.tenant_id == tenant_id,
                BatchCheckpointModel.run_id == run_id,
                BatchCheckpointModel.step_id == step_id,
            )
        )
        if row is None:
            self.session.add(
                BatchCheckpointModel(
                    checkpoint_id=uuid4(),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    step_id=step_id,
                    last_batch_sequence=last_batch_sequence,
                    cursor_value=cursor_value,
                    artifact_ref=artifact_ref,
                    artifact_checksum=artifact_checksum,
                    record_count=record_count,
                    byte_count=byte_count,
                    source_snapshot_marker=source_snapshot_marker,
                    profile_version=profile_version,
                    updated_at=now,
                )
            )
            return
        row.last_batch_sequence = last_batch_sequence
        row.cursor_value = cursor_value
        row.artifact_ref = artifact_ref
        row.artifact_checksum = artifact_checksum
        row.record_count = record_count
        row.byte_count = byte_count
        row.source_snapshot_marker = source_snapshot_marker
        row.profile_version = profile_version
        row.updated_at = now

    def start_step_attempt(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        correlation_id: UUID,
        now: datetime,
    ) -> dict[str, object]:
        active = self.session.scalars(
            select(StepAttemptModel).where(
                StepAttemptModel.step_id == step_id,
                StepAttemptModel.status == "RUNNING",
            )
        )
        for row in active:
            row.status = "FAILED"
            row.error_code = "L2_INTERNAL_ERROR"
            row.finished_at = now
        numbers = list(
            self.session.scalars(
                select(StepAttemptModel.attempt_number).where(StepAttemptModel.step_id == step_id)
            )
        )
        attempt_number = max((int(item) for item in numbers), default=0) + 1
        attempt_id = uuid4()
        self.session.add(
            StepAttemptModel(
                attempt_id=attempt_id,
                tenant_id=tenant_id,
                run_id=run_id,
                step_id=step_id,
                attempt_number=attempt_number,
                status="RUNNING",
                error_code=None,
                correlation_id=correlation_id,
                started_at=now,
                finished_at=None,
            )
        )
        step = self.session.get(StepRunModel, step_id)
        if step is not None:
            step.attempt_count = attempt_number
        return {
            "attempt_id": attempt_id,
            "attempt_number": attempt_number,
            "status": "RUNNING",
        }

    def finish_step_attempt(
        self,
        attempt_id: UUID,
        *,
        status: str,
        error_code: str | None,
        now: datetime,
    ) -> None:
        row = self.session.get(StepAttemptModel, attempt_id)
        if row is None:
            return
        row.status = status
        row.error_code = error_code
        row.finished_at = now

    def record_artifact_manifest(
        self,
        *,
        artifact_id: UUID,
        tenant_id: str,
        run_id: UUID,
        kind: str,
        uri: str,
        checksum_sha256: str,
        size_bytes: int,
        content_type: str,
        record_count: int | None,
        schema_version: str | None,
        state: str,
        created_at: datetime,
    ) -> None:
        self.session.add(
            ArtifactManifestModel(
                artifact_id=artifact_id,
                tenant_id=tenant_id,
                run_id=run_id,
                kind=kind,
                uri=uri,
                checksum_sha256=checksum_sha256,
                size_bytes=size_bytes,
                content_type=content_type,
                record_count=record_count,
                schema_version=schema_version,
                state=state,
                created_at=created_at,
            )
        )

    def mark_artifact_state(self, artifact_id: UUID, *, state: str) -> None:
        row = self.session.get(ArtifactManifestModel, artifact_id)
        if row is None:
            return
        row.state = state

    def get_extracted_batches(
        self, tenant_id: str, run_id: UUID, step_id: UUID
    ) -> list[dict[str, object]]:
        rows = self.session.scalars(
            select(ExtractedBatchManifestModel)
            .where(
                ExtractedBatchManifestModel.tenant_id == tenant_id,
                ExtractedBatchManifestModel.run_id == run_id,
                ExtractedBatchManifestModel.step_id == step_id,
            )
            .order_by(ExtractedBatchManifestModel.batch_sequence)
        )
        return [
            {
                "batch_id": row.batch_id,
                "tenant_id": row.tenant_id,
                "run_id": row.run_id,
                "step_id": row.step_id,
                "batch_sequence": row.batch_sequence,
                "cursor_start": row.cursor_start,
                "cursor_end": row.cursor_end,
                "record_count": row.record_count,
                "byte_count": row.byte_count,
                "content_checksum": row.content_checksum,
                "profile_version": row.profile_version,
                "source_snapshot_marker": row.source_snapshot_marker,
                "status": row.status,
                "artifact_id": row.artifact_id,
                "created_at": row.created_at,
            }
            for row in rows
        ]

    def record_quality_report(
        self,
        *,
        report_id: UUID,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        policy_version: str,
        dataset_disposition: str,
        accepted_count: int,
        warning_count: int,
        quarantined_count: int,
        duplicate_count: int,
        issue_counts_by_rule: Mapping[str, int],
        artifact_id: UUID | None,
        created_at: datetime,
    ) -> None:
        self.session.add(
            QualityReportModel(
                report_id=report_id,
                tenant_id=tenant_id,
                run_id=run_id,
                step_id=step_id,
                policy_version=policy_version,
                dataset_disposition=dataset_disposition,
                accepted_count=accepted_count,
                warning_count=warning_count,
                quarantined_count=quarantined_count,
                duplicate_count=duplicate_count,
                issue_counts_by_rule=dict(issue_counts_by_rule),
                artifact_id=artifact_id,
                created_at=created_at,
            )
        )

    def get_quality_report(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self.session.scalar(
            select(QualityReportModel)
            .where(
                QualityReportModel.tenant_id == tenant_id,
                QualityReportModel.run_id == run_id,
            )
            .order_by(QualityReportModel.created_at.desc())
        )
        if row is None:
            return None
        return {
            "report_id": row.report_id,
            "tenant_id": row.tenant_id,
            "run_id": row.run_id,
            "step_id": row.step_id,
            "policy_version": row.policy_version,
            "dataset_disposition": row.dataset_disposition,
            "accepted_count": row.accepted_count,
            "warning_count": row.warning_count,
            "quarantined_count": row.quarantined_count,
            "duplicate_count": row.duplicate_count,
            "issue_counts_by_rule": dict(row.issue_counts_by_rule or {}),
            "artifact_id": row.artifact_id,
            "created_at": row.created_at,
        }

    def list_artifact_manifests(self, tenant_id: str, run_id: UUID) -> list[dict[str, object]]:
        rows = self.session.scalars(
            select(ArtifactManifestModel).where(
                ArtifactManifestModel.tenant_id == tenant_id,
                ArtifactManifestModel.run_id == run_id,
            )
        ).all()
        return [
            {
                "artifact_id": row.artifact_id,
                "tenant_id": row.tenant_id,
                "run_id": row.run_id,
                "kind": row.kind,
                "uri": row.uri,
                "checksum_sha256": row.checksum_sha256,
                "size_bytes": row.size_bytes,
                "content_type": row.content_type,
                "record_count": row.record_count,
                "schema_version": row.schema_version,
                "state": row.state,
                "created_at": row.created_at,
            }
            for row in rows
        ]

    def record_outbox_event(
        self,
        *,
        event_id: UUID,
        tenant_id: str,
        run_id: UUID,
        event_type: str,
        schema_version: str,
        payload: Mapping[str, Any],
        state: str,
        correlation_id: UUID,
        created_at: datetime,
    ) -> None:
        self.session.add(
            OutboxEventModel(
                event_id=event_id,
                tenant_id=tenant_id,
                run_id=run_id,
                event_type=event_type,
                schema_version=schema_version,
                payload=dict(payload),
                state=state,
                correlation_id=correlation_id,
                created_at=created_at,
            )
        )

    def optimistic_version(self, tenant_id: str, run_id: UUID) -> int | None:
        run = self.get_run(tenant_id, run_id)
        if run is None:
            return None
        return as_int(run["optimistic_version"])

    def attach_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        run_id: UUID | None,
        status: InboxStatus,
        error_code: str | None = None,
    ) -> None:
        inbox = self.session.scalar(
            select(InboxEventModel).where(
                InboxEventModel.tenant_id == tenant_id,
                InboxEventModel.event_id == event_id,
            )
        )
        if inbox is None:
            return
        inbox.status = status.value
        inbox.run_id = run_id
        if error_code is not None:
            inbox.error_code = error_code
        inbox.updated_at = datetime.now(tz=UTC)

    def record_plan_read_attempt(self, tenant_id: str, event_id: UUID) -> int:
        inbox = self.session.scalar(
            select(InboxEventModel).where(
                InboxEventModel.tenant_id == tenant_id,
                InboxEventModel.event_id == event_id,
            )
        )
        if inbox is None:
            return 0
        inbox.attempt_count = int(inbox.attempt_count) + 1
        inbox.updated_at = datetime.now(tz=UTC)
        return int(inbox.attempt_count)

    def replace_workflow_snapshot(self, snapshot_id: UUID, **changes: object) -> None:
        del snapshot_id, changes
        reject_snapshot_mutation()

    def persist_queued_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> bool:
        tenant_id = str(run["tenant_id"])
        existing = self.get_run_by_plan(
            tenant_id, run["processing_plan_id"], run["processing_plan_version"]
        )
        if existing is not None:
            self.attach_inbox(
                tenant_id=tenant_id,
                event_id=inbox_event_id,
                run_id=UUID(str(existing["run_id"])),
                status=InboxStatus.DEDUPLICATED,
            )
            return False
        nested = self.session.begin_nested()
        try:
            self._insert_queued(run=run, snapshot=snapshot, step=step, outbox=outbox)
            self.session.flush()
            nested.commit()
        except IntegrityError as error:
            nested.rollback()
            name = _constraint_name(error)
            if name not in _RACE_CONSTRAINTS and name is not None:
                raise
            raced = self.get_run_by_plan(
                tenant_id, run["processing_plan_id"], run["processing_plan_version"]
            )
            if raced is None:
                raise
            self.attach_inbox(
                tenant_id=tenant_id,
                event_id=inbox_event_id,
                run_id=UUID(str(raced["run_id"])),
                status=InboxStatus.DEDUPLICATED,
            )
            return False
        self.attach_inbox(
            tenant_id=tenant_id,
            event_id=inbox_event_id,
            run_id=run["run_id"],
            status=InboxStatus.ACCEPTED,
        )
        return True

    def persist_blocked_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
    ) -> bool:
        tenant_id = str(run["tenant_id"])
        existing = self.get_run_by_plan(
            tenant_id, run["processing_plan_id"], run["processing_plan_version"]
        )
        if existing is not None:
            self.attach_inbox(
                tenant_id=tenant_id,
                event_id=inbox_event_id,
                run_id=UUID(str(existing["run_id"])),
                status=InboxStatus.DEDUPLICATED,
                error_code=str(run.get("error_code") or existing.get("error_code")),
            )
            return False
        nested = self.session.begin_nested()
        try:
            self.session.add(
                ProcessingRunModel(
                    run_id=run["run_id"],
                    tenant_id=run["tenant_id"],
                    origin_event_id=run["origin_event_id"],
                    processing_plan_id=run["processing_plan_id"],
                    processing_plan_version=run["processing_plan_version"],
                    plan_fingerprint=run["plan_fingerprint"],
                    asset_id=run["asset_id"],
                    asset_version=run["asset_version"],
                    asset_type=run["asset_type"],
                    source_id=run["source_id"],
                    source_type=run["source_type"],
                    route=run["route"] or None,
                    status=run["status"],
                    correlation_id=run["correlation_id"],
                    workflow_snapshot_id=run["workflow_snapshot_id"],
                    error_code=run["error_code"],
                    created_at=run["created_at"],
                    updated_at=run["updated_at"],
                )
            )
            self.session.flush()
            nested.commit()
        except IntegrityError as error:
            nested.rollback()
            name = _constraint_name(error)
            if name not in _RACE_CONSTRAINTS and name is not None:
                raise
            raced = self.get_run_by_plan(
                tenant_id, run["processing_plan_id"], run["processing_plan_version"]
            )
            if raced is None:
                raise
            self.attach_inbox(
                tenant_id=tenant_id,
                event_id=inbox_event_id,
                run_id=UUID(str(raced["run_id"])),
                status=InboxStatus.DEDUPLICATED,
            )
            return False
        self.attach_inbox(
            tenant_id=tenant_id,
            event_id=inbox_event_id,
            run_id=run["run_id"],
            status=InboxStatus.ACCEPTED,
            error_code=str(run["error_code"]) if run.get("error_code") else None,
        )
        return True

    def _insert_queued(
        self,
        *,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> None:
        self.session.add(
            ProcessingRunModel(
                run_id=run["run_id"],
                tenant_id=run["tenant_id"],
                origin_event_id=run["origin_event_id"],
                processing_plan_id=run["processing_plan_id"],
                processing_plan_version=run["processing_plan_version"],
                plan_fingerprint=run["plan_fingerprint"],
                asset_id=run["asset_id"],
                asset_version=run["asset_version"],
                asset_type=run["asset_type"],
                source_id=run["source_id"],
                source_type=run["source_type"],
                route=run["route"],
                status=run["status"],
                correlation_id=run["correlation_id"],
                workflow_snapshot_id=run["workflow_snapshot_id"],
                error_code=run["error_code"],
                created_at=run["created_at"],
                updated_at=run["updated_at"],
            )
        )
        self.session.add(
            WorkflowSnapshotModel(
                snapshot_id=snapshot["snapshot_id"],
                tenant_id=snapshot["tenant_id"],
                run_id=snapshot["run_id"],
                origin_event_id=snapshot["origin_event_id"],
                processing_plan_id=snapshot["processing_plan_id"],
                processing_plan_version=snapshot["processing_plan_version"],
                plan_fingerprint=snapshot["plan_fingerprint"],
                asset_id=snapshot["asset_id"],
                asset_version=snapshot["asset_version"],
                asset_type=snapshot["asset_type"],
                route=snapshot["route"],
                recommended_processors=list(snapshot["recommended_processors"]),
                workflow_definition_version=snapshot["workflow_definition_version"],
                policy_version=snapshot["policy_version"],
                correlation_id=snapshot["correlation_id"],
                raw_reference=snapshot["raw_reference"],
                created_at=snapshot["created_at"],
            )
        )
        if step is not None:
            self.session.add(
                StepRunModel(
                    step_id=step["step_id"],
                    tenant_id=step["tenant_id"],
                    run_id=step["run_id"],
                    step_key=step["step_key"],
                    status=step["status"],
                    created_at=step["created_at"],
                )
            )
        command_type = str(outbox.get("command_type") or ENQUEUE_STRUCTURED_EXTRACTION)
        logical_outbox_key(str(run["tenant_id"]), run["run_id"], command_type)
        self.session.add(
            Layer2OutboxCommandModel(
                command_id=outbox["command_id"],
                tenant_id=outbox["tenant_id"],
                run_id=outbox["run_id"],
                command_type=command_type,
                payload=dict(outbox["payload"]),
                state=outbox["state"],
                correlation_id=outbox["correlation_id"],
                created_at=outbox["created_at"],
                updated_at=outbox["created_at"],
            )
        )


def _constraint_name(error: IntegrityError) -> str | None:
    diagnostic = getattr(error.orig, "diag", None)
    name = getattr(diagnostic, "constraint_name", None)
    return str(name) if name is not None else None


def _run_mapping(row: ProcessingRunModel) -> dict[str, object]:
    return {
        "run_id": row.run_id,
        "tenant_id": row.tenant_id,
        "status": row.status,
        "processing_plan_id": row.processing_plan_id,
        "processing_plan_version": row.processing_plan_version,
        "asset_id": row.asset_id,
        "asset_version": row.asset_version,
        "asset_type": row.asset_type,
        "source_id": row.source_id,
        "source_type": row.source_type,
        "route": row.route,
        "origin_event_id": row.origin_event_id,
        "plan_fingerprint": row.plan_fingerprint,
        "error_code": row.error_code,
        "correlation_id": row.correlation_id,
        "workflow_snapshot_id": row.workflow_snapshot_id,
        "current_phase": row.current_phase,
        "optimistic_version": row.optimistic_version,
        "dataset_disposition": row.dataset_disposition,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _outbox_mapping(row: Layer2OutboxCommandModel) -> dict[str, object]:
    return {
        "command_id": row.command_id,
        "tenant_id": row.tenant_id,
        "run_id": row.run_id,
        "command_type": row.command_type,
        "payload": dict(row.payload),
        "state": row.state,
        "attempt_count": row.attempt_count,
        "last_error_code": row.last_error_code,
        "available_at": row.available_at,
        "correlation_id": row.correlation_id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


class SqlIntakeStore:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    @contextmanager
    def transaction(self) -> Iterator[SqlIntakeUnitOfWork]:
        session = self._session_factory()
        try:
            yield SqlIntakeUnitOfWork(session)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
