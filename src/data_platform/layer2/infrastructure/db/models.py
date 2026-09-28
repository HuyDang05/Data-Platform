"""Layer 2 tenant-scoped SQLAlchemy persistence mappings."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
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
            "status IN ('RECEIVED','VALIDATING','PLANNED','QUEUED','BLOCKED','FAILED',"
            "'CANCELLED')",
            name="ck_processing_runs_status",
        ),
        CheckConstraint("status <> 'RUNNING'", name="ck_processing_runs_no_running"),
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
    status: Mapped[str] = mapped_column(String(16), nullable=False)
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
        CheckConstraint("status IN ('PLANNED','QUEUED')", name="ck_step_runs_status"),
        PrimaryKeyConstraint("step_id", name="pk_step_runs"),
    )

    step_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_key: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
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
        PrimaryKeyConstraint("command_id", name="pk_outbox_commands"),
    )

    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    command_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[Any] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
