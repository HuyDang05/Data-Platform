"""Expand Layer 1 catalog for publications, ProcessingPlan, and handoff outbox.

Revision ID: f007_0007
Revises: f006_0006
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f007_0007"
down_revision: str | None = "f006_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"
_STATUSES = (
    "('PENDING','PUBLISHING','SUCCEEDED','RETRYING','FAILED','CONFLICT',"
    "'RECONCILIATION_REQUIRED')"
)
_PLAN = "('DRAFT','READY','SUPERSEDED','BLOCKED','STALE')"
_OUTBOX = "('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')"


def upgrade() -> None:
    op.create_table(
        "publications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("desired_catalog_version", sa.Integer(), nullable=False),
        sa.Column("mapping_version", sa.String(length=128), nullable=False),
        sa.Column("projection_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("catalog_ref", sa.String(length=512), nullable=True),
        sa.Column("external_id", sa.String(length=256), nullable=True),
        sa.Column("external_version", sa.String(length=64), nullable=True),
        sa.Column("etag", sa.String(length=128), nullable=True),
        sa.Column("processing_plan_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("processing_plan_version", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("expected_asset_version", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_publications"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_publications_tenant_id"),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_publications_idempotency"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_publications_asset",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("asset_version >= 1", name="ck_publications_asset_version"),
        sa.CheckConstraint("desired_catalog_version >= 1", name="ck_publications_desired"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_publications_attempts"),
        sa.CheckConstraint(f"status IN {_STATUSES}", name="ck_publications_status"),
        schema=SCHEMA,
    )
    op.create_table(
        "publication_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", sa.String(length=32), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("retryable", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_publication_attempts"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            [f"{SCHEMA}.publications.tenant_id", f"{SCHEMA}.publications.id"],
            name="fk_publication_attempts_publication",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("attempt_number >= 1", name="ck_publication_attempts_number"),
        schema=SCHEMA,
    )
    op.create_table(
        "catalog_projections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("desired_catalog_version", sa.Integer(), nullable=False),
        sa.Column("catalog_fqn", sa.String(length=512), nullable=False),
        sa.Column("mapping_version", sa.String(length=128), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("body", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_catalog_projections"),
        sa.UniqueConstraint(
            "tenant_id",
            "publication_id",
            "desired_catalog_version",
            name="uq_catalog_projections_version",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            [f"{SCHEMA}.publications.tenant_id", f"{SCHEMA}.publications.id"],
            name="fk_catalog_projections_publication",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "catalog_references",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(length=256), nullable=False),
        sa.Column("catalog_kind", sa.String(length=32), nullable=False),
        sa.Column("catalog_fqn", sa.String(length=512), nullable=False),
        sa.Column("external_version", sa.String(length=64), nullable=False),
        sa.Column("etag", sa.String(length=128), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_catalog_references"),
        sa.UniqueConstraint("tenant_id", "catalog_fqn", name="uq_catalog_references_fqn"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            [f"{SCHEMA}.publications.tenant_id", f"{SCHEMA}.publications.id"],
            name="fk_catalog_references_publication",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "processing_plans",
        sa.Column("processing_plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_plan_version", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("asset_type", sa.String(length=64), nullable=False),
        sa.Column("trust_state", sa.String(length=16), nullable=False),
        sa.Column("catalog_ref", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("raw_reference", sa.String(length=1024), nullable=False),
        sa.Column("recommended_processors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint(
            "processing_plan_id", "processing_plan_version", name="pk_processing_plans"
        ),
        sa.CheckConstraint("processing_plan_version >= 1", name="ck_processing_plans_version"),
        sa.CheckConstraint("schema_version = '1.0'", name="ck_processing_plans_schema"),
        sa.CheckConstraint(f"status IN {_PLAN}", name="ck_processing_plans_status"),
        schema=SCHEMA,
    )
    op.create_table(
        "publication_outbox_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("schema_version", sa.String(length=8), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name="pk_publication_outbox_events"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            [f"{SCHEMA}.publications.tenant_id", f"{SCHEMA}.publications.id"],
            name="fk_publication_outbox_publication",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"state IN {_OUTBOX}", name="ck_publication_outbox_state"),
        schema=SCHEMA,
    )
    op.create_table(
        "reconciliation_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("publication_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("internal_version", sa.Integer(), nullable=False),
        sa.Column("external_version", sa.String(length=64), nullable=True),
        sa.Column("etag_stored", sa.String(length=128), nullable=True),
        sa.Column("etag_seen", sa.String(length=128), nullable=True),
        sa.Column("field_diff", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_reconciliation_reports"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            [f"{SCHEMA}.publications.tenant_id", f"{SCHEMA}.publications.id"],
            name="fk_reconciliation_reports_publication",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer1_catalog.publications) THEN "
        "RAISE EXCEPTION 'remove F007 catalog-publication rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_table("reconciliation_reports", schema=SCHEMA)
    op.drop_table("publication_outbox_events", schema=SCHEMA)
    op.drop_table("processing_plans", schema=SCHEMA)
    op.drop_table("catalog_references", schema=SCHEMA)
    op.drop_table("catalog_projections", schema=SCHEMA)
    op.drop_table("publication_attempts", schema=SCHEMA)
    op.drop_table("publications", schema=SCHEMA)
