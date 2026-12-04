"""Create the F000 foundation operational schema.

Revision ID: f000_0001
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f000_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("foundation",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS platform_core")
    op.create_table(
        "smoke_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("producer", sa.String(length=64), nullable=False),
        sa.Column("environment_id", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("request_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("dispatch_state", sa.String(length=16), nullable=False),
        sa.Column("dispatch_attempt_count", sa.Integer(), nullable=False),
        sa.Column("execution_attempt_count", sa.Integer(), nullable=False),
        sa.Column("execution_token", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=256), nullable=True),
        sa.Column("retryable", sa.Boolean(), nullable=True),
        sa.Column("build_version", sa.String(length=32), nullable=False),
        sa.Column("source_revision", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retained_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("row_version", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "state IN ('queued','running','succeeded','failed','timed_out') "
            "AND dispatch_state IN ('pending','published','unconfirmed')",
            name="ck_smoke_runs_states",
        ),
        sa.CheckConstraint(
            "dispatch_attempt_count >= 0 AND execution_attempt_count >= 0 AND row_version > 0",
            name="ck_smoke_runs_counters",
        ),
        sa.CheckConstraint("deadline_at > created_at", name="ck_smoke_runs_deadline"),
        sa.CheckConstraint(
            "(state = 'succeeded' AND result_payload IS NOT NULL AND error_code IS NULL "
            "AND error_message IS NULL AND retryable IS NULL AND completed_at IS NOT NULL) "
            "OR (state <> 'succeeded' AND result_payload IS NULL)",
            name="ck_smoke_runs_result_consistency",
        ),
        sa.CheckConstraint(
            "(state IN ('failed','timed_out') AND error_code IS NOT NULL "
            "AND error_message IS NOT NULL AND retryable IS NOT NULL AND completed_at IS NOT NULL) "
            "OR state NOT IN ('failed','timed_out')",
            name="ck_smoke_runs_failure_consistency",
        ),
        sa.CheckConstraint(
            "state NOT IN ('queued','running') OR "
            "(result_payload IS NULL AND completed_at IS NULL)",
            name="ck_smoke_runs_active_consistency",
        ),
        sa.CheckConstraint(
            "state <> 'running' OR (execution_token IS NOT NULL "
            "AND execution_attempt_count >= 1 AND started_at IS NOT NULL)",
            name="ck_smoke_runs_running_consistency",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "environment_id",
            "tenant_id",
            "actor_id",
            "idempotency_key",
            name="uq_smoke_runs_scoped_idempotency",
        ),
        schema="platform_core",
    )
    op.create_index(
        "ix_smoke_runs_scoped_lookup",
        "smoke_runs",
        ["environment_id", "tenant_id", "id", "state"],
        schema="platform_core",
    )
    op.create_index(
        "ix_smoke_runs_reconciliation",
        "smoke_runs",
        ["state", "deadline_at"],
        schema="platform_core",
    )
    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("environment_id", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("result", sa.String(length=16), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("build_version", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "result IN ('allowed','denied','failed')", name="ck_audit_events_result"
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="platform_core",
    )
    op.create_index(
        "ix_audit_events_scoped_time",
        "audit_events",
        ["environment_id", "tenant_id", "occurred_at"],
        schema="platform_core",
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_scoped_time", table_name="audit_events", schema="platform_core")
    op.drop_table("audit_events", schema="platform_core")
    op.drop_index("ix_smoke_runs_reconciliation", table_name="smoke_runs", schema="platform_core")
    op.drop_index("ix_smoke_runs_scoped_lookup", table_name="smoke_runs", schema="platform_core")
    op.drop_table("smoke_runs", schema="platform_core")
    op.execute("DROP SCHEMA IF EXISTS platform_core")
