"""Expand Layer 1 catalog for documentation context indexing and retrieval.

Revision ID: f004_0004
Revises: f003_0003
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f004_0004"
down_revision: str | None = "f003_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"
_OPERATION_TYPES = "('connection_test','discovery','index_document')"
_LEGACY_OPERATION_TYPES = "('connection_test','discovery')"


def upgrade() -> None:
    op.drop_constraint("ck_operation_runs_states", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_states",
        "operation_runs",
        f"operation_type IN {_OPERATION_TYPES} AND state IN "
        "('queued','starting','running','succeeded','partial_success','failed',"
        "'cancel_requested','cancelled','timed_out') "
        "AND dispatch_state IN ('pending','published','unconfirmed')",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_runs_scope_version", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_scope_version",
        "operation_runs",
        "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
        "(operation_type IN ('connection_test','index_document') AND scope_version IS NULL)",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_requests_type", "operation_requests", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_requests_type",
        "operation_requests",
        f"operation_type IN {_OPERATION_TYPES}",
        schema=SCHEMA,
    )

    op.create_table(
        "document_indexes",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("document_asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_role", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("current_document_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("current_index_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_index_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", "document_asset_id", name="pk_document_indexes"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "document_asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_document_indexes_asset",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_document_indexes_source",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "document_role IN ('DATA_DICTIONARY','ERD','SRS','SYSTEM_DESIGN','API_SPEC',"
            "'SOP','GLOSSARY','OTHER','UNKNOWN') AND state IN "
            "('REGISTERED','PARSING','INDEXING','INDEXED','PARTIAL','FAILED',"
            "'SUPERSEDED','ARCHIVED')",
            name="ck_document_indexes_state",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("document_asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version_number", sa.Integer(), nullable=False),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("indexing_policy_version", sa.String(length=128), nullable=False),
        sa.Column("parser_profile", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_document_versions"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_document_versions_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "document_asset_id",
            "content_checksum",
            "indexing_policy_version",
            name="uq_document_versions_logical",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "document_asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_document_versions_asset",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("asset_version_number > 0", name="ck_document_versions_asset_version"),
        schema=SCHEMA,
    )
    op.create_table(
        "index_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("lexical_profile", sa.String(length=128), nullable=False),
        sa.Column("semantic_profile", sa.String(length=128), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_index_snapshots"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_index_snapshots_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "document_version_id"],
            [f"{SCHEMA}.document_versions.tenant_id", f"{SCHEMA}.document_versions.id"],
            name="fk_index_snapshots_version",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "state IN ('BUILDING','PUBLISHED','ABANDONED') AND chunk_count >= 0 "
            "AND warning_count >= 0 AND ((state = 'PUBLISHED' AND published_at IS NOT NULL) "
            "OR (state <> 'PUBLISHED' AND published_at IS NULL))",
            name="ck_index_snapshots_state",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "parsed_blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("heading_path", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("location", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_checksum", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_parsed_blocks"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_parsed_blocks_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "document_version_id"],
            [f"{SCHEMA}.document_versions.tenant_id", f"{SCHEMA}.document_versions.id"],
            name="fk_parsed_blocks_version",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("ordinal >= 0", name="ck_parsed_blocks_ordinal"),
        schema=SCHEMA,
    )
    op.create_table(
        "document_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_asset_version", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("heading_path", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("location", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("content_checksum", sa.String(length=64), nullable=False),
        sa.Column("parser_profile", sa.String(length=128), nullable=False),
        sa.Column("chunker_profile", sa.String(length=128), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("exact_terms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("search_vector", postgresql.TSVECTOR(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_document_chunks"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_document_chunks_tenant_id"),
        sa.UniqueConstraint(
            "document_version_id",
            "fingerprint",
            "snapshot_id",
            name="uq_document_chunks_fingerprint",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "document_version_id"],
            [f"{SCHEMA}.document_versions.tenant_id", f"{SCHEMA}.document_versions.id"],
            name="fk_document_chunks_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "snapshot_id"],
            [f"{SCHEMA}.index_snapshots.tenant_id", f"{SCHEMA}.index_snapshots.id"],
            name="fk_document_chunks_snapshot",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "position >= 0 AND source_asset_version > 0 AND "
            "state IN ('ACTIVE','SUPERSEDED','TOMBSTONED')",
            name="ck_document_chunks_state",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_document_chunks_search_vector",
        "document_chunks",
        ["search_vector"],
        unique=False,
        schema=SCHEMA,
        postgresql_using="gin",
    )
    op.create_table(
        "retrieval_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("principal_id", sa.String(length=128), nullable=False),
        sa.Column("target_asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_asset_version", sa.Integer(), nullable=False),
        sa.Column("retrieval_policy_version", sa.String(length=128), nullable=False),
        sa.Column("query_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("retrieval_method", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("access_filtered_count", sa.Integer(), nullable=False),
        sa.Column("context_package_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_retrieval_runs"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_retrieval_runs_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "target_asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_retrieval_runs_target",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "target_asset_version > 0 AND access_filtered_count >= 0 AND "
            "retrieval_method IN ('HYBRID','LEXICAL_ONLY') AND status IN "
            "('SUCCEEDED','NO_RESULT','PARTIAL','ACCESS_FILTERED','FAILED')",
            name="ck_retrieval_runs_status",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "context_packages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("retrieval_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_context_packages"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_context_packages_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "retrieval_id"],
            [f"{SCHEMA}.retrieval_runs.tenant_id", f"{SCHEMA}.retrieval_runs.id"],
            name="fk_context_packages_retrieval",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer1_catalog.operation_runs "
        "WHERE operation_type = 'index_document') OR "
        "EXISTS (SELECT 1 FROM layer1_catalog.document_indexes) THEN "
        "RAISE EXCEPTION 'remove F004 documentation-context rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_table("context_packages", schema=SCHEMA)
    op.drop_table("retrieval_runs", schema=SCHEMA)
    op.drop_index("ix_document_chunks_search_vector", table_name="document_chunks", schema=SCHEMA)
    op.drop_table("document_chunks", schema=SCHEMA)
    op.drop_table("parsed_blocks", schema=SCHEMA)
    op.drop_table("index_snapshots", schema=SCHEMA)
    op.drop_table("document_versions", schema=SCHEMA)
    op.drop_table("document_indexes", schema=SCHEMA)
    op.drop_constraint("ck_operation_requests_type", "operation_requests", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_requests_type",
        "operation_requests",
        f"operation_type IN {_LEGACY_OPERATION_TYPES}",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_runs_scope_version", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_scope_version",
        "operation_runs",
        "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
        "(operation_type = 'connection_test' AND scope_version IS NULL)",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_runs_states", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_states",
        "operation_runs",
        f"operation_type IN {_LEGACY_OPERATION_TYPES} AND state IN "
        "('queued','starting','running','succeeded','partial_success','failed',"
        "'cancel_requested','cancelled','timed_out') "
        "AND dispatch_state IN ('pending','published','unconfirmed')",
        schema=SCHEMA,
    )
