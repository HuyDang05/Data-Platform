"""Layer 2 tenant-scoped SQLAlchemy persistence mappings."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from data_platform.layer2.infrastructure.db.base import Base


class ProcessingRunModel(Base):
    __tablename__ = "processing_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "run_id", name="uq_processing_runs_tenant_id"),
        UniqueConstraint(
            "tenant_id",
            "processing_plan_id",
            "processing_plan_version",
            name="uq_processing_runs_semantic",
        ),
        CheckConstraint("processing_plan_version >= 1", name="ck_processing_runs_plan_version"),
        CheckConstraint("asset_version >= 1", name="ck_processing_runs_asset_version"),
        CheckConstraint(
            "status IN ('RECEIVED','VALIDATING','PLANNED','QUEUED','RUNNING','RETRYING',"
            "'PARTIAL','READY_FOR_ENTITY_RESOLUTION','BLOCKED','FAILED',"
            "'CANCEL_REQUESTED','CANCELLED')",
            name="ck_processing_runs_status",
        ),
        CheckConstraint(
            "current_phase IS NULL OR current_phase IN "
            "('PREFLIGHT','EXTRACTING','NORMALIZING','QUALITY_VALIDATION','STAGING','COMPLETE')",
            name="ck_processing_runs_phase",
        ),
        CheckConstraint(
            "dataset_disposition IS NULL OR dataset_disposition IN "
            "('PASS','PASS_WITH_WARNINGS','FAIL')",
            name="ck_processing_runs_disposition",
        ),
        CheckConstraint("optimistic_version >= 0", name="ck_processing_runs_optimistic"),
        PrimaryKeyConstraint("run_id", name="pk_processing_runs"),
    )

    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    origin_event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    processing_plan_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    processing_plan_version: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    route: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    current_phase: Mapped[str | None] = mapped_column(String(32))
    optimistic_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dataset_disposition: Mapped[str | None] = mapped_column(String(32))
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    workflow_snapshot_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class InboxEventModel(Base):
    __tablename__ = "inbox_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_id", name="uq_inbox_events_delivery"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_inbox_events_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('RECEIVED','ACCEPTED','DEDUPLICATED','REJECTED','FAILED')",
            name="ck_inbox_events_status",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_inbox_events_attempts"),
        PrimaryKeyConstraint("inbox_id", name="pk_inbox_events"),
    )

    inbox_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    processing_plan_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    processing_plan_version: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WorkflowSnapshotModel(Base):
    __tablename__ = "workflow_snapshots"
    __table_args__ = (
        UniqueConstraint("tenant_id", "run_id", name="uq_workflow_snapshots_run"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_workflow_snapshots_run",
            ondelete="RESTRICT",
        ),
        PrimaryKeyConstraint("snapshot_id", name="pk_workflow_snapshots"),
    )

    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    origin_event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    processing_plan_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    processing_plan_version: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    route: Mapped[str] = mapped_column(String(64), nullable=False)
    recommended_processors: Mapped[Any] = mapped_column(JSONB, nullable=False)
    workflow_definition_version: Mapped[str] = mapped_column(String(128), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    raw_reference: Mapped[str | None] = mapped_column(String(1024))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StepRunModel(Base):
    __tablename__ = "step_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "run_id", "step_key", name="uq_step_runs_key"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_step_runs_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('PLANNED','QUEUED','PREFLIGHT','RUNNING','CHECKPOINTED','RETRYING',"
            "'SUCCEEDED','SUCCEEDED_WITH_WARNINGS','PARTIAL','BLOCKED','FAILED','CANCELLED')",
            name="ck_step_runs_status",
        ),
        CheckConstraint(
            "phase IS NULL OR phase IN "
            "('PREFLIGHT','EXTRACTING','NORMALIZING','QUALITY_VALIDATION','STAGING','COMPLETE')",
            name="ck_step_runs_phase",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_step_runs_attempts"),
        PrimaryKeyConstraint("step_id", name="pk_step_runs"),
    )

    step_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_key: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    phase: Mapped[str | None] = mapped_column(String(32))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Layer2OutboxCommandModel(Base):
    __tablename__ = "outbox_commands"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "run_id",
            "command_type",
            name="uq_outbox_commands_logical",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_outbox_commands_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "state IN ('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')",
            name="ck_outbox_commands_state",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_outbox_commands_attempts"),
        PrimaryKeyConstraint("command_id", name="pk_outbox_commands"),
    )

    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    command_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[Any] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StepAttemptModel(Base):
    __tablename__ = "step_attempts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "step_id", "attempt_number", name="uq_step_attempts_number"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_step_attempts_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint("attempt_number >= 1", name="ck_step_attempts_number"),
        PrimaryKeyConstraint("attempt_id", name="pk_step_attempts"),
    )

    attempt_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64))
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BatchCheckpointModel(Base):
    __tablename__ = "batch_checkpoints"
    __table_args__ = (
        UniqueConstraint("tenant_id", "run_id", "step_id", name="uq_batch_checkpoints_step"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_batch_checkpoints_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint("last_batch_sequence >= 0", name="ck_batch_checkpoints_sequence"),
        CheckConstraint("record_count >= 0", name="ck_batch_checkpoints_records"),
        CheckConstraint("byte_count >= 0", name="ck_batch_checkpoints_bytes"),
        PrimaryKeyConstraint("checkpoint_id", name="pk_batch_checkpoints"),
    )

    checkpoint_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    last_batch_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    cursor_value: Mapped[str] = mapped_column(String(256), nullable=False)
    artifact_ref: Mapped[str | None] = mapped_column(String(1024))
    artifact_checksum: Mapped[str | None] = mapped_column(String(64))
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    byte_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_snapshot_marker: Mapped[str | None] = mapped_column(String(256))
    profile_version: Mapped[str] = mapped_column(String(128), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AccessAttemptModel(Base):
    __tablename__ = "access_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_access_attempts_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint("duration_ms >= 0", name="ck_access_attempts_duration"),
        PrimaryKeyConstraint("access_id", name="pk_access_attempts"),
    )

    access_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    binding_id: Mapped[str] = mapped_column(String(128), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64))
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ArtifactManifestModel(Base):
    __tablename__ = "artifact_manifests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_artifact_manifests_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "state IN ('WRITTEN','COMMITTED','ORPHAN','DELETED')",
            name="ck_artifact_manifests_state",
        ),
        CheckConstraint("size_bytes >= 0", name="ck_artifact_manifests_size"),
        PrimaryKeyConstraint("artifact_id", name="pk_artifact_manifests"),
    )

    artifact_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    uri: Mapped[str] = mapped_column(String(2048), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    record_count: Mapped[int | None] = mapped_column(Integer)
    schema_version: Mapped[str | None] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ExtractedBatchManifestModel(Base):
    __tablename__ = "extracted_batch_manifests"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "run_id",
            "step_id",
            "batch_sequence",
            name="uq_extracted_batches_sequence",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_extracted_batches_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint("batch_sequence >= 1", name="ck_extracted_batches_sequence"),
        PrimaryKeyConstraint("batch_id", name="pk_extracted_batch_manifests"),
    )

    batch_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    batch_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    cursor_start: Mapped[str] = mapped_column(String(256), nullable=False)
    cursor_end: Mapped[str] = mapped_column(String(256), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    byte_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_version: Mapped[str] = mapped_column(String(128), nullable=False)
    source_snapshot_marker: Mapped[str | None] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QualityReportModel(Base):
    __tablename__ = "quality_reports"
    __table_args__ = (
        UniqueConstraint("tenant_id", "run_id", "step_id", name="uq_quality_reports_step"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_quality_reports_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "dataset_disposition IN ('PASS','PASS_WITH_WARNINGS','FAIL')",
            name="ck_quality_reports_disposition",
        ),
        PrimaryKeyConstraint("report_id", name="pk_quality_reports"),
    )

    report_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_disposition: Mapped[str] = mapped_column(String(32), nullable=False)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False)
    quarantined_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False)
    issue_counts_by_rule: Mapped[Any] = mapped_column(JSONB, nullable=False)
    artifact_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OutboxEventModel(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_id", name="uq_outbox_events_delivery"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer2_processing.processing_runs.tenant_id",
                "layer2_processing.processing_runs.run_id",
            ],
            name="fk_outbox_events_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "state IN ('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')",
            name="ck_outbox_events_state",
        ),
        PrimaryKeyConstraint("event_id", name="pk_outbox_events"),
    )

    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    payload: Mapped[Any] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
