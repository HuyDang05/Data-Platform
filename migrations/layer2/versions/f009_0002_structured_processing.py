"""Layer 2 structured processing schema. Independent of Layer 1 revision chain.

Revision ID: f009_0002
Revises: f008_0001
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f009_0002"
down_revision: str | None = "f008_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer2_processing"
_RUN = (
    "('RECEIVED','VALIDATING','PLANNED','QUEUED','RUNNING','RETRYING','PARTIAL',"
    "'READY_FOR_ENTITY_RESOLUTION','BLOCKED','FAILED','CANCEL_REQUESTED','CANCELLED')"
)
_STEP = (
    "('PLANNED','QUEUED','PREFLIGHT','RUNNING','CHECKPOINTED','RETRYING','SUCCEEDED',"
    "'SUCCEEDED_WITH_WARNINGS','PARTIAL','BLOCKED','FAILED','CANCELLED')"
)
_PHASE = (
    "('PREFLIGHT','EXTRACTING','NORMALIZING','QUALITY_VALIDATION','STAGING','COMPLETE')"
)
_OUTBOX = "('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')"
_EVENT = "('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')"
_ARTIFACT = "('WRITTEN','COMMITTED','ORPHAN','DELETED')"
_DISPOSITION = "('PASS','PASS_WITH_WARNINGS','FAIL')"


def upgrade() -> None:
    op.alter_column(
        "processing_runs",
        "status",
        existing_type=sa.String(length=16),
        type_=sa.String(length=64),
        schema=SCHEMA,
    )
    op.alter_column(
        "step_runs",
        "status",
        existing_type=sa.String(length=16),
        type_=sa.String(length=64),
        schema=SCHEMA,
    )
    op.drop_constraint(
        "ck_processing_runs_no_running",
        "processing_runs",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_constraint(
        "ck_processing_runs_status",
        "processing_runs",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_constraint(
        "ck_step_runs_status",
        "step_runs",
        schema=SCHEMA,
        type_="check",
    )
    op.create_check_constraint(
        "ck_processing_runs_status",
        "processing_runs",
        f"status IN {_RUN}",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_step_runs_status",
        "step_runs",
        f"status IN {_STEP}",
        schema=SCHEMA,
    )
    op.add_column(
        "processing_runs",
        sa.Column("current_phase", sa.String(length=32), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "processing_runs",
        sa.Column(
            "optimistic_version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "processing_runs",
        sa.Column("dataset_disposition", sa.String(length=32), nullable=True),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_processing_runs_phase",
        "processing_runs",
        f"current_phase IS NULL OR current_phase IN {_PHASE}",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_processing_runs_disposition",
        "processing_runs",
        f"dataset_disposition IS NULL OR dataset_disposition IN {_DISPOSITION}",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_processing_runs_optimistic",
        "processing_runs",
        "optimistic_version >= 0",
        schema=SCHEMA,
    )
    op.add_column(
        "step_runs",
        sa.Column("phase", sa.String(length=32), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "step_runs",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        schema=SCHEMA,
    )
    op.add_column(
        "step_runs",
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "step_runs",
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_step_runs_phase",
        "step_runs",
        f"phase IS NULL OR phase IN {_PHASE}",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_step_runs_attempts",
        "step_runs",
        "attempt_count >= 0",
        schema=SCHEMA,
    )
    op.add_column(
        "outbox_commands",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        schema=SCHEMA,
    )
    op.add_column(
        "outbox_commands",
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "outbox_commands",
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "outbox_commands",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_outbox_commands_attempts",
        "outbox_commands",
        "attempt_count >= 0",
        schema=SCHEMA,
    )
    op.create_table(
        "step_attempts",
        sa.Column("attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("attempt_id", name="pk_step_attempts"),
        sa.UniqueConstraint(
            "tenant_id",
            "step_id",
            "attempt_number",
            name="uq_step_attempts_number",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_step_attempts_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("attempt_number >= 1", name="ck_step_attempts_number"),
        schema=SCHEMA,
    )
    op.create_table(
        "batch_checkpoints",
        sa.Column("checkpoint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("last_batch_sequence", sa.Integer(), nullable=False),
        sa.Column("cursor_value", sa.String(length=256), nullable=False),
        sa.Column("artifact_ref", sa.String(length=1024), nullable=True),
        sa.Column("artifact_checksum", sa.String(length=64), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("byte_count", sa.BigInteger(), nullable=False),
        sa.Column("source_snapshot_marker", sa.String(length=256), nullable=True),
        sa.Column("profile_version", sa.String(length=128), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("checkpoint_id", name="pk_batch_checkpoints"),
        sa.UniqueConstraint("tenant_id", "run_id", "step_id", name="uq_batch_checkpoints_step"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_batch_checkpoints_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("last_batch_sequence >= 0", name="ck_batch_checkpoints_sequence"),
        sa.CheckConstraint("record_count >= 0", name="ck_batch_checkpoints_records"),
        sa.CheckConstraint("byte_count >= 0", name="ck_batch_checkpoints_bytes"),
        schema=SCHEMA,
    )
    op.create_table(
        "access_attempts",
        sa.Column("access_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("binding_id", sa.String(length=128), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("access_id", name="pk_access_attempts"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_access_attempts_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("duration_ms >= 0", name="ck_access_attempts_duration"),
        schema=SCHEMA,
    )
    op.create_table(
        "artifact_manifests",
        sa.Column("artifact_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("uri", sa.String(length=2048), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=True),
        sa.Column("schema_version", sa.String(length=32), nullable=True),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("artifact_id", name="pk_artifact_manifests"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_artifact_manifests_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"state IN {_ARTIFACT}", name="ck_artifact_manifests_state"),
        sa.CheckConstraint("size_bytes >= 0", name="ck_artifact_manifests_size"),
        schema=SCHEMA,
    )
    op.create_table(
        "extracted_batch_manifests",
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_sequence", sa.Integer(), nullable=False),
        sa.Column("cursor_start", sa.String(length=256), nullable=False),
        sa.Column("cursor_end", sa.String(length=256), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("byte_count", sa.BigInteger(), nullable=False),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("profile_version", sa.String(length=128), nullable=False),
        sa.Column("source_snapshot_marker", sa.String(length=256), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("batch_id", name="pk_extracted_batch_manifests"),
        sa.UniqueConstraint(
            "tenant_id",
            "run_id",
            "step_id",
            "batch_sequence",
            name="uq_extracted_batches_sequence",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_extracted_batches_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("batch_sequence >= 1", name="ck_extracted_batches_sequence"),
        schema=SCHEMA,
    )
    op.create_table(
        "quality_reports",
        sa.Column("report_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_version", sa.String(length=128), nullable=False),
        sa.Column("dataset_disposition", sa.String(length=32), nullable=False),
        sa.Column("accepted_count", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("quarantined_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("issue_counts_by_rule", postgresql.JSONB(), nullable=False),
        sa.Column("artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("report_id", name="pk_quality_reports"),
        sa.UniqueConstraint("tenant_id", "run_id", "step_id", name="uq_quality_reports_step"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_quality_reports_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"dataset_disposition IN {_DISPOSITION}",
            name="ck_quality_reports_disposition",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "outbox_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name="pk_outbox_events"),
        sa.UniqueConstraint("tenant_id", "event_id", name="uq_outbox_events_delivery"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.processing_runs.tenant_id", f"{SCHEMA}.processing_runs.run_id"],
            name="fk_outbox_events_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"state IN {_EVENT}", name="ck_outbox_events_state"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer2_processing.artifact_manifests) "
        "OR EXISTS (SELECT 1 FROM layer2_processing.batch_checkpoints) "
        "OR EXISTS (SELECT 1 FROM layer2_processing.quality_reports) "
        "OR EXISTS (SELECT 1 FROM layer2_processing.outbox_events) THEN "
        "RAISE EXCEPTION 'remove F009 structured-processing rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_table("outbox_events", schema=SCHEMA)
    op.drop_table("quality_reports", schema=SCHEMA)
    op.drop_table("extracted_batch_manifests", schema=SCHEMA)
    op.drop_table("artifact_manifests", schema=SCHEMA)
    op.drop_table("access_attempts", schema=SCHEMA)
    op.drop_table("batch_checkpoints", schema=SCHEMA)
    op.drop_table("step_attempts", schema=SCHEMA)
    op.drop_constraint(
        "ck_outbox_commands_attempts",
        "outbox_commands",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_column("outbox_commands", "updated_at", schema=SCHEMA)
    op.drop_column("outbox_commands", "available_at", schema=SCHEMA)
    op.drop_column("outbox_commands", "last_error_code", schema=SCHEMA)
    op.drop_column("outbox_commands", "attempt_count", schema=SCHEMA)
    op.drop_constraint("ck_step_runs_attempts", "step_runs", schema=SCHEMA, type_="check")
    op.drop_constraint("ck_step_runs_phase", "step_runs", schema=SCHEMA, type_="check")
    op.drop_column("step_runs", "finished_at", schema=SCHEMA)
    op.drop_column("step_runs", "started_at", schema=SCHEMA)
    op.drop_column("step_runs", "attempt_count", schema=SCHEMA)
    op.drop_column("step_runs", "phase", schema=SCHEMA)
    op.drop_constraint(
        "ck_processing_runs_optimistic",
        "processing_runs",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_constraint(
        "ck_processing_runs_disposition",
        "processing_runs",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_constraint("ck_processing_runs_phase", "processing_runs", schema=SCHEMA, type_="check")
    op.drop_column("processing_runs", "dataset_disposition", schema=SCHEMA)
    op.drop_column("processing_runs", "optimistic_version", schema=SCHEMA)
    op.drop_column("processing_runs", "current_phase", schema=SCHEMA)
    op.drop_constraint("ck_step_runs_status", "step_runs", schema=SCHEMA, type_="check")
    op.drop_constraint("ck_processing_runs_status", "processing_runs", schema=SCHEMA, type_="check")
    op.create_check_constraint(
        "ck_step_runs_status",
        "step_runs",
        "status IN ('PLANNED','QUEUED')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_processing_runs_status",
        "processing_runs",
        "status IN ('RECEIVED','VALIDATING','PLANNED','QUEUED','BLOCKED','FAILED','CANCELLED')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_processing_runs_no_running",
        "processing_runs",
        "status <> 'RUNNING'",
        schema=SCHEMA,
    )
    op.alter_column(
        "step_runs",
        "status",
        existing_type=sa.String(length=64),
        type_=sa.String(length=16),
        schema=SCHEMA,
    )
    op.alter_column(
        "processing_runs",
        "status",
        existing_type=sa.String(length=64),
        type_=sa.String(length=16),
        schema=SCHEMA,
    )
