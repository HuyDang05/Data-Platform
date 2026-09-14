"""Create the F001 Layer 1 source catalog.

Revision ID: f001_0001
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f001_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("layer1",)
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    op.create_table(
        "registered_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("normalized_name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=1024), nullable=True),
        sa.Column("logical_endpoint_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("lifecycle", sa.String(length=16), nullable=False),
        sa.Column("health", sa.String(length=16), nullable=False),
        sa.Column("current_configuration_version", sa.Integer(), nullable=False),
        sa.Column("current_scope_version", sa.Integer(), nullable=False),
        sa.Column("latest_connection_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("latest_discovery_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("first_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("row_version", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("source_type = 'POSTGRESQL'", name="ck_registered_sources_type"),
        sa.CheckConstraint(
            "lifecycle IN ('DRAFT','ACTIVE') AND health IN ('UNKNOWN','HEALTHY','UNHEALTHY')",
            name="ck_registered_sources_state",
        ),
        sa.CheckConstraint(
            "current_configuration_version > 0 AND current_scope_version > 0 AND row_version > 0",
            name="ck_registered_sources_versions",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_registered_sources_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id", "normalized_name", name="uq_registered_sources_tenant_name"
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "source_type",
            "logical_endpoint_fingerprint",
            name="uq_registered_sources_tenant_endpoint",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_registered_sources_tenant",
        "registered_sources",
        ["tenant_id", "id"],
        schema=SCHEMA,
    )
    op.create_table(
        "source_configurations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("host", sa.String(length=253), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("database_name", sa.String(length=63), nullable=False),
        sa.Column("credential_ref", sa.String(length=256), nullable=False),
        sa.Column("ssl_mode", sa.String(length=16), nullable=False),
        sa.Column("endpoint_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version_number > 0 AND port BETWEEN 1 AND 65535",
            name="ck_source_configurations_values",
        ),
        sa.CheckConstraint(
            "ssl_mode IN ('disable','prefer','require')",
            name="ck_source_configurations_ssl_mode",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_source_configurations_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_source_configurations_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "source_id",
            "version_number",
            name="uq_source_configurations_version",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "discovery_scopes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("rules", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("scope_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version_number > 0", name="ck_discovery_scopes_version"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_discovery_scopes_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_discovery_scopes_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id", "source_id", "version_number", name="uq_discovery_scopes_version"
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "operation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation_type", sa.String(length=24), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("dispatch_state", sa.String(length=16), nullable=False),
        sa.Column("configuration_version", sa.Integer(), nullable=False),
        sa.Column("scope_version", sa.Integer(), nullable=True),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_token", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dispatch_attempt_count", sa.Integer(), nullable=False),
        sa.Column("execution_attempt_count", sa.Integer(), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.String(length=256), nullable=True),
        sa.Column("retryable", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("row_version", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "operation_type IN ('connection_test','discovery') "
            "AND state IN ('queued','running','succeeded','failed') "
            "AND dispatch_state IN ('pending','published','unconfirmed')",
            name="ck_operation_runs_states",
        ),
        sa.CheckConstraint(
            "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
            "(operation_type = 'connection_test' AND scope_version IS NULL)",
            name="ck_operation_runs_scope_version",
        ),
        sa.CheckConstraint(
            "configuration_version > 0 AND (scope_version IS NULL OR scope_version > 0) "
            "AND dispatch_attempt_count >= 0 "
            "AND execution_attempt_count BETWEEN 0 AND 2 AND row_version > 0",
            name="ck_operation_runs_counters",
        ),
        sa.CheckConstraint("deadline_at > created_at", name="ck_operation_runs_deadline"),
        sa.CheckConstraint(
            "(state = 'succeeded' AND result_summary IS NOT NULL AND error_code IS NULL "
            "AND error_message IS NULL AND retryable IS NULL AND completed_at IS NOT NULL) "
            "OR (state <> 'succeeded' AND result_summary IS NULL)",
            name="ck_operation_runs_result",
        ),
        sa.CheckConstraint(
            "(state = 'failed' AND error_code IS NOT NULL AND error_message IS NOT NULL "
            "AND retryable IS NOT NULL AND completed_at IS NOT NULL) OR state <> 'failed'",
            name="ck_operation_runs_failure",
        ),
        sa.CheckConstraint(
            "state NOT IN ('queued','running') OR "
            "(result_summary IS NULL AND error_code IS NULL AND completed_at IS NULL)",
            name="ck_operation_runs_active",
        ),
        sa.CheckConstraint(
            "state <> 'running' OR (execution_token IS NOT NULL AND started_at IS NOT NULL "
            "AND execution_attempt_count >= 1)",
            name="ck_operation_runs_claim",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_operation_runs_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id", "configuration_version"],
            [
                f"{SCHEMA}.source_configurations.tenant_id",
                f"{SCHEMA}.source_configurations.source_id",
                f"{SCHEMA}.source_configurations.version_number",
            ],
            name="fk_operation_runs_configuration",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id", "scope_version"],
            [
                f"{SCHEMA}.discovery_scopes.tenant_id",
                f"{SCHEMA}.discovery_scopes.source_id",
                f"{SCHEMA}.discovery_scopes.version_number",
            ],
            name="fk_operation_runs_scope",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_operation_runs_tenant_id"),
        schema=SCHEMA,
    )
    op.create_index(
        "uq_operation_runs_active",
        "operation_runs",
        ["tenant_id", "source_id", "operation_type"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("state IN ('queued','running')"),
    )
    op.create_index(
        "ix_operation_runs_tenant_source",
        "operation_runs",
        ["tenant_id", "source_id", "created_at"],
        schema=SCHEMA,
    )
    op.create_table(
        "operation_requests",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation_type", sa.String(length=24), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "operation_type IN ('connection_test','discovery')",
            name="ck_operation_requests_type",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_operation_requests_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.operation_runs.tenant_id", f"{SCHEMA}.operation_runs.id"],
            name="fk_operation_requests_run",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "tenant_id",
            "source_id",
            "operation_type",
            "idempotency_key",
            name="pk_operation_requests",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "data_assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_identity", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("external_identity_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("asset_type", sa.String(length=16), nullable=False),
        sa.Column("observation_status", sa.String(length=24), nullable=False),
        sa.Column("current_metadata_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("current_version_number", sa.Integer(), nullable=False),
        sa.Column("current_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("row_version", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("asset_type IN ('TABLE','VIEW')", name="ck_data_assets_type"),
        sa.CheckConstraint(
            "observation_status IN ('ACTIVE','NOT_OBSERVED')",
            name="ck_data_assets_observation",
        ),
        sa.CheckConstraint(
            "current_version_number > 0 AND row_version > 0", name="ck_data_assets_versions"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            [f"{SCHEMA}.registered_sources.tenant_id", f"{SCHEMA}.registered_sources.id"],
            name="fk_data_assets_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "last_observed_run_id"],
            [f"{SCHEMA}.operation_runs.tenant_id", f"{SCHEMA}.operation_runs.id"],
            name="fk_data_assets_last_observed_run",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_data_assets_tenant_id"),
        sa.UniqueConstraint("tenant_id", "source_id", "id", name="uq_data_assets_tenant_source_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "source_id",
            "external_identity_fingerprint",
            name="uq_data_assets_external_identity",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_data_assets_filters",
        "data_assets",
        ["tenant_id", "source_id", "asset_type"],
        schema=SCHEMA,
    )
    op.create_table(
        "metadata_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("predecessor_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("creating_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("canonical_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("structured_diff", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version_number > 0", name="ck_metadata_versions_number"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id"],
            [
                f"{SCHEMA}.data_assets.tenant_id",
                f"{SCHEMA}.data_assets.source_id",
                f"{SCHEMA}.data_assets.id",
            ],
            name="fk_metadata_versions_asset",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "creating_run_id"],
            [f"{SCHEMA}.operation_runs.tenant_id", f"{SCHEMA}.operation_runs.id"],
            name="fk_metadata_versions_run",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id", "predecessor_version_id"],
            [
                f"{SCHEMA}.metadata_versions.tenant_id",
                f"{SCHEMA}.metadata_versions.source_id",
                f"{SCHEMA}.metadata_versions.asset_id",
                f"{SCHEMA}.metadata_versions.id",
            ],
            name="fk_metadata_versions_predecessor",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_metadata_versions_tenant_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "source_id",
            "asset_id",
            "id",
            name="uq_metadata_versions_tenant_asset_id",
        ),
        sa.UniqueConstraint(
            "tenant_id", "asset_id", "version_number", name="uq_metadata_versions_number"
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_metadata_versions_history",
        "metadata_versions",
        ["tenant_id", "asset_id", "version_number"],
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_data_assets_current_metadata",
        "data_assets",
        "metadata_versions",
        ["tenant_id", "source_id", "id", "current_metadata_version_id"],
        ["tenant_id", "source_id", "asset_id", "id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_foreign_key(
        "fk_registered_sources_latest_connection_run",
        "registered_sources",
        "operation_runs",
        ["tenant_id", "latest_connection_run_id"],
        ["tenant_id", "id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_foreign_key(
        "fk_registered_sources_latest_discovery_run",
        "registered_sources",
        "operation_runs",
        ["tenant_id", "latest_discovery_run_id"],
        ["tenant_id", "id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        deferrable=True,
        initially="DEFERRED",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_registered_sources_latest_discovery_run",
        "registered_sources",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_registered_sources_latest_connection_run",
        "registered_sources",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_data_assets_current_metadata",
        "data_assets",
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_index("ix_metadata_versions_history", table_name="metadata_versions", schema=SCHEMA)
    op.drop_table("metadata_versions", schema=SCHEMA)
    op.drop_index("ix_data_assets_filters", table_name="data_assets", schema=SCHEMA)
    op.drop_table("data_assets", schema=SCHEMA)
    op.drop_table("operation_requests", schema=SCHEMA)
    op.drop_index("ix_operation_runs_tenant_source", table_name="operation_runs", schema=SCHEMA)
    op.drop_index("uq_operation_runs_active", table_name="operation_runs", schema=SCHEMA)
    op.drop_table("operation_runs", schema=SCHEMA)
    op.drop_table("discovery_scopes", schema=SCHEMA)
    op.drop_table("source_configurations", schema=SCHEMA)
    op.drop_index("ix_registered_sources_tenant", table_name="registered_sources", schema=SCHEMA)
    op.drop_table("registered_sources", schema=SCHEMA)
    op.execute(f"DROP SCHEMA IF EXISTS {SCHEMA}")
