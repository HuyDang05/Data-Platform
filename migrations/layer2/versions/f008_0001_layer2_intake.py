"""Layer 2 intake schema. Independent of Layer 1 revision chain.

Revision ID: f008_0001
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f008_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer2_processing"
_INBOX = "('RECEIVED','ACCEPTED','DEDUPLICATED','REJECTED','FAILED')"
_RUN = "('RECEIVED','VALIDATING','PLANNED','QUEUED','BLOCKED','FAILED','CANCELLED')"
_STEP = "('PLANNED','QUEUED')"
_OUTBOX = "('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')"


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    op.create_table(
        "processing_runs",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("origin_event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_plan_version", sa.Integer(), nullable=False),
        sa.Column("plan_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("asset_type", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("route", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workflow_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("run_id", name="pk_processing_runs"),
        sa.UniqueConstraint("tenant_id", "run_id", name="uq_processing_runs_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "processing_plan_id",
            "processing_plan_version",
            name="uq_processing_runs_semantic",
        ),
        sa.CheckConstraint("processing_plan_version >= 1", name="ck_processing_runs_plan_version"),
        sa.CheckConstraint("asset_version >= 1", name="ck_processing_runs_asset_version"),
        sa.CheckConstraint(f"status IN {_RUN}", name="ck_processing_runs_status"),
        sa.CheckConstraint("status <> 'RUNNING'", name="ck_processing_runs_no_running"),
        schema=SCHEMA,
    )
    op.create_table(
        "inbox_events",
        sa.Column("inbox_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_plan_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("processing_plan_version", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("inbox_id", name="pk_inbox_events"),
        sa.UniqueConstraint("tenant_id", "event_id", name="uq_inbox_events_delivery"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_inbox_events_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"status IN {_INBOX}", name="ck_inbox_events_status"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_inbox_events_attempts"),
        schema=SCHEMA,
    )
    op.create_table(
        "workflow_snapshots",
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("origin_event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_plan_version", sa.Integer(), nullable=False),
        sa.Column("plan_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("asset_type", sa.String(length=64), nullable=False),
        sa.Column("route", sa.String(length=64), nullable=False),
        sa.Column("recommended_processors", postgresql.JSONB(), nullable=False),
        sa.Column("workflow_definition_version", sa.String(length=128), nullable=False),
        sa.Column("policy_version", sa.String(length=128), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raw_reference", sa.String(length=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id", name="pk_workflow_snapshots"),
        sa.UniqueConstraint("tenant_id", "run_id", name="uq_workflow_snapshots_run"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_workflow_snapshots_run",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "step_runs",
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_key", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("step_id", name="pk_step_runs"),
        sa.UniqueConstraint("tenant_id", "run_id", "step_key", name="uq_step_runs_key"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_step_runs_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"status IN {_STEP}", name="ck_step_runs_status"),
        schema=SCHEMA,
    )
    op.create_table(
        "outbox_commands",
        sa.Column("command_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("command_id", name="pk_outbox_commands"),
        sa.UniqueConstraint(
            "tenant_id",
            "run_id",
            "command_type",
            name="uq_outbox_commands_logical",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_outbox_commands_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"state IN {_OUTBOX}", name="ck_outbox_commands_state"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer2_processing.processing_runs) THEN "
        "RAISE EXCEPTION 'remove F008 layer2-intake rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_table("outbox_commands", schema=SCHEMA)
    op.drop_table("step_runs", schema=SCHEMA)
    op.drop_table("workflow_snapshots", schema=SCHEMA)
    op.drop_table("inbox_events", schema=SCHEMA)
    op.drop_table("processing_runs", schema=SCHEMA)
    op.execute(f"DROP SCHEMA IF EXISTS {SCHEMA}")
