"""Expand the shared Layer 1 catalog for REST and MCP capability discovery.

Revision ID: f003_0003
Revises: f002_0002
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f003_0003"
down_revision: str | None = "f002_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"


def upgrade() -> None:
    op.drop_constraint("ck_registered_sources_type", "registered_sources", schema=SCHEMA)
    op.create_check_constraint(
        "ck_registered_sources_type",
        "registered_sources",
        "source_type IN ('POSTGRESQL','PDF_COLLECTION','REST_API','MCP')",
        schema=SCHEMA,
    )

    op.alter_column(
        "source_configurations",
        "credential_ref",
        existing_type=sa.String(length=256),
        nullable=True,
        schema=SCHEMA,
    )
    op.drop_constraint(
        "ck_source_configurations_kind_payload", "source_configurations", schema=SCHEMA
    )
    op.create_check_constraint(
        "ck_source_configurations_kind_payload",
        "source_configurations",
        "version_number > 0 AND ((configuration_kind = 'POSTGRESQL' "
        "AND host IS NOT NULL AND port BETWEEN 1 AND 65535 "
        "AND database_name IS NOT NULL AND ssl_mode IN ('disable','prefer','require') "
        "AND credential_ref IS NOT NULL AND configuration_payload IS NULL) OR "
        "(configuration_kind = 'S3_COMPATIBLE_PDF' AND host IS NULL AND port IS NULL "
        "AND database_name IS NULL AND ssl_mode IS NULL AND credential_ref IS NOT NULL "
        "AND jsonb_typeof(configuration_payload) = 'object') OR "
        "(configuration_kind IN ('OPENAPI','MCP_STREAMABLE_HTTP','MCP_TRUSTED_STDIO') "
        "AND host IS NULL AND port IS NULL AND database_name IS NULL AND ssl_mode IS NULL "
        "AND jsonb_typeof(configuration_payload) = 'object'))",
        schema=SCHEMA,
    )

    op.drop_constraint("ck_discovery_scopes_version", "discovery_scopes", schema=SCHEMA)
    op.create_check_constraint(
        "ck_discovery_scopes_version",
        "discovery_scopes",
        "version_number > 0 AND scope_kind IN "
        "('RELATIONAL','FILE_PATH','API_OPERATION','MCP_CAPABILITY')",
        schema=SCHEMA,
    )

    op.drop_index("uq_operation_runs_active", table_name="operation_runs", schema=SCHEMA)
    for constraint_name in (
        "ck_operation_runs_states",
        "ck_operation_runs_result",
        "ck_operation_runs_failure",
        "ck_operation_runs_active",
        "ck_operation_runs_claim",
    ):
        op.drop_constraint(constraint_name, "operation_runs", schema=SCHEMA)
    op.alter_column(
        "operation_runs",
        "state",
        existing_type=sa.String(length=16),
        type_=sa.String(length=24),
        existing_nullable=False,
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_states",
        "operation_runs",
        "operation_type IN ('connection_test','discovery') AND state IN "
        "('queued','starting','running','succeeded','partial_success','failed',"
        "'cancel_requested','cancelled','timed_out') "
        "AND dispatch_state IN ('pending','published','unconfirmed')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_result",
        "operation_runs",
        "(state IN ('succeeded','partial_success') AND result_summary IS NOT NULL "
        "AND error_code IS NULL AND error_message IS NULL AND retryable IS NULL "
        "AND completed_at IS NOT NULL) OR "
        "(state NOT IN ('succeeded','partial_success') AND result_summary IS NULL)",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_failure",
        "operation_runs",
        "(state = 'failed' AND error_code IS NOT NULL AND error_message IS NOT NULL "
        "AND retryable IS NOT NULL AND completed_at IS NOT NULL) OR state <> 'failed'",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_active",
        "operation_runs",
        "state NOT IN ('queued','starting','running','cancel_requested') OR "
        "(result_summary IS NULL AND error_code IS NULL AND completed_at IS NULL)",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_claim",
        "operation_runs",
        "state <> 'running' OR (execution_token IS NOT NULL AND started_at IS NOT NULL "
        "AND execution_attempt_count >= 1)",
        schema=SCHEMA,
    )
    op.create_index(
        "uq_operation_runs_active",
        "operation_runs",
        ["tenant_id", "source_id", "operation_type"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("state IN ('queued','starting','running','cancel_requested')"),
    )

    op.drop_constraint("ck_data_assets_type", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_type",
        "data_assets",
        "asset_type IN "
        "('TABLE','VIEW','PDF_DOCUMENT','API_OPERATION','MCP_RESOURCE','MCP_TOOL')",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_data_assets_observation", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_observation",
        "data_assets",
        "observation_status IN ('ACTIVE','NOT_OBSERVED','DEPRECATED')",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_data_assets_validation", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_validation",
        "data_assets",
        "(asset_type <> 'PDF_DOCUMENT' AND current_validation_status IS NULL) OR "
        "(asset_type = 'PDF_DOCUMENT' AND current_validation_status IN "
        "('VALID','ENCRYPTED','INVALID','CORRUPTED','UNREADABLE'))",
        schema=SCHEMA,
    )
    op.add_column(
        "data_assets",
        sa.Column(
            "consecutive_missing_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "data_assets",
        sa.Column("current_tool_risk", sa.String(length=24), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "data_assets",
        sa.Column("current_execution_policy", sa.String(length=32), nullable=True),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_data_assets_capability_state",
        "data_assets",
        "consecutive_missing_count >= 0 AND "
        "((asset_type = 'MCP_TOOL' AND current_tool_risk IN "
        "('READ_ONLY_CANDIDATE','SIDE_EFFECTING','UNKNOWN') "
        "AND current_execution_policy IN "
        "('DENY_AUTO_INVOKE','READ_ONLY_ALLOWED','HUMAN_APPROVAL_REQUIRED')) OR "
        "(asset_type <> 'MCP_TOOL' AND current_tool_risk IS NULL "
        "AND current_execution_policy IS NULL))",
        schema=SCHEMA,
    )
    op.create_index(
        "ix_data_assets_tool_policy",
        "data_assets",
        ["tenant_id", "current_tool_risk", "current_execution_policy"],
        schema=SCHEMA,
    )

    op.add_column(
        "metadata_versions",
        sa.Column(
            "fingerprint_algorithm",
            sa.String(length=32),
            nullable=False,
            server_default="legacy-layer1",
        ),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_metadata_versions_fingerprint_algorithm",
        "metadata_versions",
        "fingerprint_algorithm IN ('legacy-layer1','sha256-jcs-f003-v1')",
        schema=SCHEMA,
    )

    op.add_column(
        "asset_issues",
        sa.Column("subject_kind", sa.String(length=24), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "asset_issues",
        sa.Column("subject_reference", sa.String(length=4096), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "asset_issues",
        sa.Column("subject_fingerprint", sa.String(length=64), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "asset_issues",
        sa.Column("document_location", sa.String(length=2048), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        "UPDATE layer1_catalog.asset_issues SET subject_kind = 'DOCUMENT', "
        "subject_reference = canonical_path, subject_fingerprint = path_fingerprint "
        "WHERE subject_kind IS NULL"
    )
    for column_name, column_type in (
        ("subject_kind", sa.String(length=24)),
        ("subject_reference", sa.String(length=4096)),
        ("subject_fingerprint", sa.String(length=64)),
    ):
        op.alter_column(
            "asset_issues",
            column_name,
            existing_type=column_type,
            nullable=False,
            schema=SCHEMA,
        )
    op.drop_constraint("ck_asset_issues_classification", "asset_issues", schema=SCHEMA)
    op.create_check_constraint(
        "ck_asset_issues_classification",
        "asset_issues",
        "severity IN ('WARNING','ERROR') AND subject_kind IN "
        "('DOCUMENT','API_OPERATION','MCP_RESOURCE','MCP_TEMPLATE','MCP_TOOL','RUN') "
        "AND code IN "
        "('UNSUPPORTED_FILE_TYPE','MIME_MISMATCH','INVALID_PDF','ENCRYPTED_PDF',"
        "'CORRUPTED_PDF','FILE_TOO_LARGE','CHECKSUM_UNAVAILABLE','FILE_READ_ERROR',"
        "'FILE_DISAPPEARED_DURING_SCAN','OBJECT_CHANGED_DURING_SCAN',"
        "'DUPLICATE_OPERATION_ID','DUPLICATE_CAPABILITY_IDENTITY',"
        "'OPENAPI_REFERENCE_UNRESOLVED','OPENAPI_REFERENCE_BLOCKED',"
        "'OPENAPI_REFERENCE_CIRCULAR','OPENAPI_REFERENCE_BUDGET_EXCEEDED',"
        "'MCP_CAPABILITY_INVALID','MCP_LIST_INCOMPLETE','TOOL_SAFETY_UNKNOWN',"
        "'TOOL_SAFETY_CONFLICT')",
        schema=SCHEMA,
    )
    op.drop_constraint("uq_asset_issues_run_path_code", "asset_issues", schema=SCHEMA)
    op.create_index(
        "uq_asset_issues_run_subject_code_location",
        "asset_issues",
        [
            "tenant_id",
            "run_id",
            "subject_fingerprint",
            "code",
            sa.text("COALESCE(document_location, '')"),
        ],
        unique=True,
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer1_catalog.registered_sources "
        "WHERE source_type IN ('REST_API','MCP')) OR "
        "EXISTS (SELECT 1 FROM layer1_catalog.data_assets "
        "WHERE asset_type IN ('API_OPERATION','MCP_RESOURCE','MCP_TOOL')) THEN "
        "RAISE EXCEPTION 'remove F003 REST/MCP rows before downgrade'; "
        "END IF; END $$"
    )

    op.drop_index(
        "uq_asset_issues_run_subject_code_location",
        table_name="asset_issues",
        schema=SCHEMA,
    )
    op.create_unique_constraint(
        "uq_asset_issues_run_path_code",
        "asset_issues",
        ["tenant_id", "run_id", "path_fingerprint", "code"],
        schema=SCHEMA,
    )
    op.drop_constraint("ck_asset_issues_classification", "asset_issues", schema=SCHEMA)
    op.create_check_constraint(
        "ck_asset_issues_classification",
        "asset_issues",
        "severity IN ('WARNING','ERROR') AND "
        "code IN ('UNSUPPORTED_FILE_TYPE','MIME_MISMATCH','INVALID_PDF','ENCRYPTED_PDF',"
        "'CORRUPTED_PDF','FILE_TOO_LARGE','CHECKSUM_UNAVAILABLE','FILE_READ_ERROR',"
        "'FILE_DISAPPEARED_DURING_SCAN','OBJECT_CHANGED_DURING_SCAN')",
        schema=SCHEMA,
    )
    for column_name in (
        "document_location",
        "subject_fingerprint",
        "subject_reference",
        "subject_kind",
    ):
        op.drop_column("asset_issues", column_name, schema=SCHEMA)

    op.drop_constraint(
        "ck_metadata_versions_fingerprint_algorithm", "metadata_versions", schema=SCHEMA
    )
    op.drop_column("metadata_versions", "fingerprint_algorithm", schema=SCHEMA)

    op.drop_index("ix_data_assets_tool_policy", table_name="data_assets", schema=SCHEMA)
    op.drop_constraint("ck_data_assets_capability_state", "data_assets", schema=SCHEMA)
    op.drop_column("data_assets", "current_execution_policy", schema=SCHEMA)
    op.drop_column("data_assets", "current_tool_risk", schema=SCHEMA)
    op.drop_column("data_assets", "consecutive_missing_count", schema=SCHEMA)
    op.drop_constraint("ck_data_assets_validation", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_validation",
        "data_assets",
        "(asset_type IN ('TABLE','VIEW') AND current_validation_status IS NULL) OR "
        "(asset_type = 'PDF_DOCUMENT' AND current_validation_status IN "
        "('VALID','ENCRYPTED','INVALID','CORRUPTED','UNREADABLE'))",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_data_assets_observation", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_observation",
        "data_assets",
        "observation_status IN ('ACTIVE','NOT_OBSERVED')",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_data_assets_type", "data_assets", schema=SCHEMA)
    op.create_check_constraint(
        "ck_data_assets_type",
        "data_assets",
        "asset_type IN ('TABLE','VIEW','PDF_DOCUMENT')",
        schema=SCHEMA,
    )

    op.drop_index("uq_operation_runs_active", table_name="operation_runs", schema=SCHEMA)
    for constraint_name in (
        "ck_operation_runs_states",
        "ck_operation_runs_result",
        "ck_operation_runs_failure",
        "ck_operation_runs_active",
        "ck_operation_runs_claim",
    ):
        op.drop_constraint(constraint_name, "operation_runs", schema=SCHEMA)
    op.alter_column(
        "operation_runs",
        "state",
        existing_type=sa.String(length=24),
        type_=sa.String(length=16),
        existing_nullable=False,
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_states",
        "operation_runs",
        "operation_type IN ('connection_test','discovery') "
        "AND state IN ('queued','running','succeeded','failed') "
        "AND dispatch_state IN ('pending','published','unconfirmed')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_result",
        "operation_runs",
        "(state = 'succeeded' AND result_summary IS NOT NULL AND error_code IS NULL "
        "AND error_message IS NULL AND retryable IS NULL AND completed_at IS NOT NULL) "
        "OR (state <> 'succeeded' AND result_summary IS NULL)",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_failure",
        "operation_runs",
        "(state = 'failed' AND error_code IS NOT NULL AND error_message IS NOT NULL "
        "AND retryable IS NOT NULL AND completed_at IS NOT NULL) OR state <> 'failed'",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_active",
        "operation_runs",
        "state NOT IN ('queued','running') OR "
        "(result_summary IS NULL AND error_code IS NULL AND completed_at IS NULL)",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_operation_runs_claim",
        "operation_runs",
        "state <> 'running' OR (execution_token IS NOT NULL AND started_at IS NOT NULL "
        "AND execution_attempt_count >= 1)",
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

    op.drop_constraint("ck_discovery_scopes_version", "discovery_scopes", schema=SCHEMA)
    op.create_check_constraint(
        "ck_discovery_scopes_version",
        "discovery_scopes",
        "version_number > 0 AND scope_kind IN ('RELATIONAL','FILE_PATH')",
        schema=SCHEMA,
    )

    op.drop_constraint(
        "ck_source_configurations_kind_payload", "source_configurations", schema=SCHEMA
    )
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
    op.alter_column(
        "source_configurations",
        "credential_ref",
        existing_type=sa.String(length=256),
        nullable=False,
        schema=SCHEMA,
    )

    op.drop_constraint("ck_registered_sources_type", "registered_sources", schema=SCHEMA)
    op.create_check_constraint(
        "ck_registered_sources_type",
        "registered_sources",
        "source_type IN ('POSTGRESQL','PDF_COLLECTION')",
        schema=SCHEMA,
    )
