"""Expand Layer 1 catalog for HITL review tasks and verified annotations.

Revision ID: f006_0006
Revises: f005_0005
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f006_0006"
down_revision: str | None = "f005_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"
_STATUSES = (
    "('PENDING','CLAIMED','MORE_CONTEXT','APPROVED','APPROVED_WITH_EDITS',"
    "'REJECTED','STALE','EXPIRED','CANCELLED')"
)
_TYPES = (
    "('SEMANTIC_REVIEW','SENSITIVITY_PII_REVIEW','CONFLICT_REVIEW',"
    "'STALE_REVERIFICATION','SECURITY_REVIEW')"
)
_PRIORITIES = "('LOW','NORMAL','HIGH','CRITICAL')"
_ASSIGN = "('UNASSIGNED','ASSIGNED','CLAIMED','RELEASED')"
_QUORUM = "('NOT_REQUIRED','PENDING','SATISFIED','CONFLICTED')"
_SLA = "('ON_TIME','DUE_SOON','OVERDUE')"
_ROLES = "('DATA_STEWARD','DOMAIN_REVIEWER','SECURITY_REVIEWER','PLATFORM_ADMIN')"
_ACTIONS = "('APPROVE','APPROVE_WITH_EDITS','REJECT','REQUEST_MORE_CONTEXT')"
_ANN_STATUS = "('VERIFIED','STALE')"
_OUTBOX = "('pending','published')"


def upgrade() -> None:
    op.create_table(
        "review_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("classification_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("evidence_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("review_type", sa.String(length=32), nullable=False),
        sa.Column("reason_codes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("primary_reason_code", sa.String(length=64), nullable=False),
        sa.Column("required_domain", sa.String(length=128), nullable=True),
        sa.Column("required_role", sa.String(length=32), nullable=False),
        sa.Column("required_approval_count", sa.Integer(), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("assignment_status", sa.String(length=16), nullable=False),
        sa.Column("claimed_by", sa.String(length=64), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sla_status", sa.String(length=16), nullable=False),
        sa.Column("quorum_status", sa.String(length=16), nullable=False),
        sa.Column("policy_version", sa.String(length=128), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("causation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_review_tasks"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_review_tasks_tenant_id"),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_review_tasks_idempotency"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "classification_run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_review_tasks_run",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_review_tasks_asset",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("version >= 1", name="ck_review_tasks_version"),
        sa.CheckConstraint("asset_version > 0", name="ck_review_tasks_asset_version"),
        sa.CheckConstraint("required_approval_count >= 1", name="ck_review_tasks_approvals"),
        sa.CheckConstraint(f"status IN {_STATUSES}", name="ck_review_tasks_status"),
        sa.CheckConstraint(f"review_type IN {_TYPES}", name="ck_review_tasks_type"),
        sa.CheckConstraint(f"priority IN {_PRIORITIES}", name="ck_review_tasks_priority"),
        sa.CheckConstraint(f"assignment_status IN {_ASSIGN}", name="ck_review_tasks_assignment"),
        sa.CheckConstraint(f"quorum_status IN {_QUORUM}", name="ck_review_tasks_quorum"),
        sa.CheckConstraint(f"sla_status IN {_SLA}", name="ck_review_tasks_sla"),
        sa.CheckConstraint(f"required_role IN {_ROLES}", name="ck_review_tasks_role"),
        schema=SCHEMA,
    )
    op.create_index(
        "uq_review_tasks_active_bundle",
        "review_tasks",
        [
            "tenant_id",
            "asset_id",
            "asset_version",
            "input_fingerprint",
            "policy_version",
            "primary_reason_code",
        ],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("status IN ('PENDING','CLAIMED','MORE_CONTEXT')"),
    )
    op.create_table(
        "review_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("from_actor_id", sa.String(length=64), nullable=True),
        sa.Column("to_actor_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.String(length=2000), nullable=True),
        sa.Column("task_version_after", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_review_assignments"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "task_id"],
            [f"{SCHEMA}.review_tasks.tenant_id", f"{SCHEMA}.review_tasks.id"],
            name="fk_review_assignments_task",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "action IN ('CLAIM','RELEASE','REASSIGN')",
            name="ck_review_assignments_action",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "review_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_version_seen", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("reviewer_id", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=2000), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("quorum_status_after", sa.String(length=16), nullable=False),
        sa.Column("publish_eligible", sa.Boolean(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_review_decisions"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_review_decisions_tenant_id"),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_review_decisions_idempotency"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "task_id"],
            [f"{SCHEMA}.review_tasks.tenant_id", f"{SCHEMA}.review_tasks.id"],
            name="fk_review_decisions_task",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"action IN {_ACTIONS}", name="ck_review_decisions_action"),
        schema=SCHEMA,
    )
    op.create_table(
        "review_votes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_review_votes"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            [f"{SCHEMA}.review_decisions.tenant_id", f"{SCHEMA}.review_decisions.id"],
            name="fk_review_votes_decision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "task_id"],
            [f"{SCHEMA}.review_tasks.tenant_id", f"{SCHEMA}.review_tasks.id"],
            name="fk_review_votes_task",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "field_corrections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_path", sa.String(length=128), nullable=False),
        sa.Column("old_value", sa.String(length=4000), nullable=False),
        sa.Column("new_value", sa.String(length=4000), nullable=False),
        sa.Column("reason", sa.String(length=2000), nullable=False),
        sa.Column("controlled_ref", sa.String(length=128), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_field_corrections"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            [f"{SCHEMA}.review_decisions.tenant_id", f"{SCHEMA}.review_decisions.id"],
            name="fk_field_corrections_decision",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "verified_annotations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("annotation_version", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("target_level", sa.String(length=16), nullable=False),
        sa.Column("field_name", sa.String(length=256), nullable=True),
        sa.Column("annotation_type", sa.String(length=32), nullable=False),
        sa.Column("verified_value", sa.String(length=4000), nullable=False),
        sa.Column("controlled_ref", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("policy_version", sa.String(length=128), nullable=False),
        sa.Column("effective", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", "annotation_version", name="pk_verified_annotations"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            [f"{SCHEMA}.review_decisions.tenant_id", f"{SCHEMA}.review_decisions.id"],
            name="fk_verified_annotations_decision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_verified_annotations_asset",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"status IN {_ANN_STATUS}", name="ck_verified_annotations_status"),
        sa.CheckConstraint("target_level IN ('ASSET','FIELD')", name="ck_verified_annotations_target"),
        schema=SCHEMA,
    )
    op.create_table(
        "review_outbox_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("review_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_version", sa.Integer(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("causation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name="pk_review_outbox_events"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "review_task_id"],
            [f"{SCHEMA}.review_tasks.tenant_id", f"{SCHEMA}.review_tasks.id"],
            name="fk_review_outbox_task",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"state IN {_OUTBOX}", name="ck_review_outbox_state"),
        schema=SCHEMA,
    )
    op.create_table(
        "publish_eligibility",
        sa.Column("command_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("review_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verified_annotation_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("eligible", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("command_id", name="pk_publish_eligibility"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            [f"{SCHEMA}.review_decisions.tenant_id", f"{SCHEMA}.review_decisions.id"],
            name="fk_publish_eligibility_decision",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("eligible IS TRUE", name="ck_publish_eligibility_true"),
        schema=SCHEMA,
    )
    op.create_table(
        "feedback_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("decision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_feedback_records"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            [f"{SCHEMA}.review_decisions.tenant_id", f"{SCHEMA}.review_decisions.id"],
            name="fk_feedback_records_decision",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "reverification_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("previous_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_decision_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("new_task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_reverification_links"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "previous_task_id"],
            [f"{SCHEMA}.review_tasks.tenant_id", f"{SCHEMA}.review_tasks.id"],
            name="fk_reverification_previous_task",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "new_task_id"],
            [f"{SCHEMA}.review_tasks.tenant_id", f"{SCHEMA}.review_tasks.id"],
            name="fk_reverification_new_task",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "previous_decision_id"],
            [f"{SCHEMA}.review_decisions.tenant_id", f"{SCHEMA}.review_decisions.id"],
            name="fk_reverification_previous_decision",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer1_catalog.review_tasks) THEN "
        "RAISE EXCEPTION 'remove F006 hitl-review rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_table("reverification_links", schema=SCHEMA)
    op.drop_table("feedback_records", schema=SCHEMA)
    op.drop_table("publish_eligibility", schema=SCHEMA)
    op.drop_table("review_outbox_events", schema=SCHEMA)
    op.drop_table("verified_annotations", schema=SCHEMA)
    op.drop_table("field_corrections", schema=SCHEMA)
    op.drop_table("review_votes", schema=SCHEMA)
    op.drop_table("review_decisions", schema=SCHEMA)
    op.drop_table("review_assignments", schema=SCHEMA)
    op.drop_index("uq_review_tasks_active_bundle", table_name="review_tasks", schema=SCHEMA)
    op.drop_table("review_tasks", schema=SCHEMA)
