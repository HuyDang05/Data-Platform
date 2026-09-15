"""Expand the shared Layer 1 catalog for PDF collection discovery.

Revision ID: f002_0002
Revises: f001_0001
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f002_0002"
down_revision: str | None = "f001_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"


def upgrade() -> None:
    op.drop_constraint("ck_registered_sources_type", "registered_sources", schema=SCHEMA)
    op.create_check_constraint(
        "ck_registered_sources_type",
        "registered_sources",
        "source_type IN ('POSTGRESQL','PDF_COLLECTION')",
        schema=SCHEMA,
    )

    op.add_column(
        "source_configurations",
        sa.Column("configuration_kind", sa.String(length=32), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "source_configurations",
        sa.Column(
            "configuration_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        schema=SCHEMA,
    )
    op.execute(
        "UPDATE layer1_catalog.source_configurations SET configuration_kind = 'POSTGRESQL' "
        "WHERE configuration_kind IS NULL"
    )
    op.alter_column(
        "source_configurations",
        "configuration_kind",
        existing_type=sa.String(length=32),
        nullable=False,
        schema=SCHEMA,
    )
    for column_name, column_type in (
        ("host", sa.String(length=253)),
        ("port", sa.Integer()),
        ("database_name", sa.String(length=63)),
        ("ssl_mode", sa.String(length=16)),
    ):
        op.alter_column(
            "source_configurations",
            column_name,
            existing_type=column_type,
            nullable=True,
            schema=SCHEMA,
        )
    op.drop_constraint("ck_source_configurations_values", "source_configurations", schema=SCHEMA)
    op.drop_constraint("ck_source_configurations_ssl_mode", "source_configurations", schema=SCHEMA)
    op.create_check_constraint(
        "ck_source_configurations_kind_payload",
        "source_configurations",
        "version_number > 0 AND ((configuration_kind = 'POSTGRESQL' "
        "AND host IS NOT NULL AND port BETWEEN 1 AND 65535 "
        "AND database_name IS NOT NULL AND ssl_mode IN ('disable','prefer','require') "
        "AND configuration_payload IS NULL) OR "
        "(configuration_kind = 'S3_COMPATIBLE_PDF' AND host IS NULL AND port IS NULL "
        "AND database_name IS NULL AND ssl_mode IS NULL "
        "AND jsonb_typeof(configuration_payload) = 'object'))",
        schema=SCHEMA,
    )

    op.add_column(
        "discovery_scopes",
        sa.Column("scope_kind", sa.String(length=16), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        "UPDATE layer1_catalog.discovery_scopes SET scope_kind = 'RELATIONAL' "
        "WHERE scope_kind IS NULL"
    )
    op.alter_column(
        "discovery_scopes",
        "scope_kind",
        existing_type=sa.String(length=16),
        nullable=False,
        schema=SCHEMA,
    )
    op.drop_constraint("ck_discovery_scopes_version", "discovery_scopes", schema=SCHEMA)
    op.create_check_constraint(
        "ck_discovery_scopes_version",
        "discovery_scopes",
        "version_number > 0 AND scope_kind IN ('RELATIONAL','FILE_PATH')",
        schema=SCHEMA,
    )

    op.drop_constraint("ck_data_assets_type", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_type",
        "data_assets",
        "asset_type IN ('TABLE','VIEW','PDF_DOCUMENT')",
        schema=SCHEMA,
    )
    op.alter_column(
        "data_assets",
        "display_name",
        existing_type=sa.String(length=128),
        type_=sa.String(length=1024),
        existing_nullable=False,
        schema=SCHEMA,
    )
    op.add_column(
        "data_assets",
        sa.Column("current_validation_status", sa.String(length=16), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "data_assets",
        sa.Column("observation_status_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "data_assets",
        sa.Column("observation_status_changed_at", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        "UPDATE layer1_catalog.data_assets SET "
        "observation_status_run_id = last_observed_run_id, "
        "observation_status_changed_at = last_observed_at "
        "WHERE observation_status_run_id IS NULL OR observation_status_changed_at IS NULL"
    )
    op.alter_column(
        "data_assets",
        "observation_status_run_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
        schema=SCHEMA,
    )
    op.alter_column(
        "data_assets",
        "observation_status_changed_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_data_assets_observation_status_run",
        "data_assets",
        "operation_runs",
        ["tenant_id", "observation_status_run_id"],
        ["tenant_id", "id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_data_assets_validation",
        "data_assets",
        "(asset_type IN ('TABLE','VIEW') AND current_validation_status IS NULL) OR "
        "(asset_type = 'PDF_DOCUMENT' AND current_validation_status IN "
        "('VALID','ENCRYPTED','INVALID','CORRUPTED','UNREADABLE'))",
        schema=SCHEMA,
    )
    op.drop_index("ix_data_assets_filters", table_name="data_assets", schema=SCHEMA)
    op.create_index(
        "ix_data_assets_filters",
        "data_assets",
        [
            "tenant_id",
            "source_id",
            "asset_type",
            "observation_status",
            "current_validation_status",
        ],
        schema=SCHEMA,
    )

    op.create_table(
        "asset_issues",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("canonical_path", sa.String(length=1024), nullable=False),
        sa.Column("path_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=8), nullable=False),
        sa.Column("safe_message", sa.String(length=256), nullable=False),
        sa.Column("retryable", sa.Boolean(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "severity IN ('WARNING','ERROR') AND "
            "code IN ('UNSUPPORTED_FILE_TYPE','MIME_MISMATCH','INVALID_PDF','ENCRYPTED_PDF',"
            "'CORRUPTED_PDF','FILE_TOO_LARGE','CHECKSUM_UNAVAILABLE','FILE_READ_ERROR',"
            "'FILE_DISAPPEARED_DURING_SCAN','OBJECT_CHANGED_DURING_SCAN')",
            name="ck_asset_issues_classification",
        ),
        sa.CheckConstraint(
            "metadata_version_id IS NULL OR asset_id IS NOT NULL",
            name="ck_asset_issues_metadata_asset",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_asset_issues_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.operation_runs.tenant_id", f"{SCHEMA}.operation_runs.id"],
            name="fk_asset_issues_run",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id"],
            [
                f"{SCHEMA}.data_assets.tenant_id",
                f"{SCHEMA}.data_assets.source_id",
                f"{SCHEMA}.data_assets.id",
            ],
            name="fk_asset_issues_asset",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id", "metadata_version_id"],
            [
                f"{SCHEMA}.metadata_versions.tenant_id",
                f"{SCHEMA}.metadata_versions.source_id",
                f"{SCHEMA}.metadata_versions.asset_id",
                f"{SCHEMA}.metadata_versions.id",
            ],
            name="fk_asset_issues_metadata_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_asset_issues_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "run_id",
            "path_fingerprint",
            "code",
            name="uq_asset_issues_run_path_code",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_asset_issues_filters",
        "asset_issues",
        ["tenant_id", "source_id", "run_id", "asset_id"],
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer1_catalog.registered_sources "
        "WHERE source_type = 'PDF_COLLECTION') OR "
        "EXISTS (SELECT 1 FROM layer1_catalog.data_assets "
        "WHERE asset_type = 'PDF_DOCUMENT') THEN "
        "RAISE EXCEPTION 'remove F002 PDF rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_index("ix_asset_issues_filters", table_name="asset_issues", schema=SCHEMA)
    op.drop_table("asset_issues", schema=SCHEMA)

    op.drop_index("ix_data_assets_filters", table_name="data_assets", schema=SCHEMA)
    op.drop_constraint("ck_data_assets_validation", "data_assets", schema=SCHEMA)
    op.drop_constraint(
        "fk_data_assets_observation_status_run",
        "data_assets",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column("data_assets", "observation_status_changed_at", schema=SCHEMA)
    op.drop_column("data_assets", "observation_status_run_id", schema=SCHEMA)
    op.drop_column("data_assets", "current_validation_status", schema=SCHEMA)
    op.alter_column(
        "data_assets",
        "display_name",
        existing_type=sa.String(length=1024),
        type_=sa.String(length=128),
        existing_nullable=False,
        schema=SCHEMA,
    )
    op.drop_constraint("ck_data_assets_type", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_type",
        "data_assets",
        "asset_type IN ('TABLE','VIEW')",
        schema=SCHEMA,
    )
    op.create_index(
        "ix_data_assets_filters",
        "data_assets",
        ["tenant_id", "source_id", "asset_type"],
        schema=SCHEMA,
    )

    op.drop_constraint("ck_discovery_scopes_version", "discovery_scopes", schema=SCHEMA)
    op.drop_column("discovery_scopes", "scope_kind", schema=SCHEMA)
    op.create_check_constraint(
        "ck_discovery_scopes_version",
        "discovery_scopes",
        "version_number > 0",
        schema=SCHEMA,
    )

    op.drop_constraint(
        "ck_source_configurations_kind_payload", "source_configurations", schema=SCHEMA
    )
    for column_name, column_type in (
        ("host", sa.String(length=253)),
        ("port", sa.Integer()),
        ("database_name", sa.String(length=63)),
        ("ssl_mode", sa.String(length=16)),
    ):
        op.alter_column(
            "source_configurations",
            column_name,
            existing_type=column_type,
            nullable=False,
            schema=SCHEMA,
        )
    op.drop_column("source_configurations", "configuration_payload", schema=SCHEMA)
    op.drop_column("source_configurations", "configuration_kind", schema=SCHEMA)
    op.create_check_constraint(
        "ck_source_configurations_values",
        "source_configurations",
        "version_number > 0 AND port BETWEEN 1 AND 65535",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_source_configurations_ssl_mode",
        "source_configurations",
        "ssl_mode IN ('disable','prefer','require')",
        schema=SCHEMA,
    )

    op.drop_constraint("ck_registered_sources_type", "registered_sources", schema=SCHEMA)
    op.create_check_constraint(
        "ck_registered_sources_type",
        "registered_sources",
        "source_type = 'POSTGRESQL'",
        schema=SCHEMA,
    )
