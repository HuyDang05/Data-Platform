"""Layer 1 tenant-scoped SQLAlchemy persistence mappings."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKeyConstraint,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from data_platform.layer1.infrastructure.db.base import Base


class RegisteredSourceModel(Base):
    __tablename__ = "registered_sources"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_registered_sources_tenant_id"),
        UniqueConstraint("tenant_id", "normalized_name", name="uq_registered_sources_tenant_name"),
        UniqueConstraint(
            "tenant_id",
            "source_type",
            "logical_endpoint_fingerprint",
            name="uq_registered_sources_tenant_endpoint",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "latest_connection_run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_registered_sources_latest_connection_run",
            use_alter=True,
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "latest_discovery_run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_registered_sources_latest_discovery_run",
            use_alter=True,
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint(
            "source_type IN ('POSTGRESQL','PDF_COLLECTION','REST_API','MCP')",
            name="ck_registered_sources_type",
        ),
        CheckConstraint(
            "lifecycle IN ('DRAFT','ACTIVE') AND health IN ('UNKNOWN','HEALTHY','UNHEALTHY')",
            name="ck_registered_sources_state",
        ),
        CheckConstraint(
            "current_configuration_version > 0 AND current_scope_version > 0 AND row_version > 0",
            name="ck_registered_sources_versions",
        ),
        Index("ix_registered_sources_tenant", "tenant_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    logical_endpoint_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    lifecycle: Mapped[str] = mapped_column(String(16), nullable=False)
    health: Mapped[str] = mapped_column(String(16), nullable=False)
    current_configuration_version: Mapped[int] = mapped_column(Integer, nullable=False)
    current_scope_version: Mapped[int] = mapped_column(Integer, nullable=False)
    latest_connection_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    latest_discovery_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    first_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    row_version: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)


class SourceConfigurationModel(Base):
    __tablename__ = "source_configurations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_source_configurations_tenant_id"),
        UniqueConstraint(
            "tenant_id",
            "source_id",
            "version_number",
            name="uq_source_configurations_version",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_source_configurations_source",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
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
            name="ck_source_configurations_kind_payload",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    configuration_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    configuration_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    host: Mapped[str | None] = mapped_column(String(253))
    port: Mapped[int | None] = mapped_column(Integer)
    database_name: Mapped[str | None] = mapped_column(String(63))
    credential_ref: Mapped[str | None] = mapped_column(String(256))
    ssl_mode: Mapped[str | None] = mapped_column(String(16))
    endpoint_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DiscoveryScopeModel(Base):
    __tablename__ = "discovery_scopes"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_discovery_scopes_tenant_id"),
        UniqueConstraint(
            "tenant_id", "source_id", "version_number", name="uq_discovery_scopes_version"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_discovery_scopes_source",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "version_number > 0 AND scope_kind IN "
            "('RELATIONAL','FILE_PATH','API_OPERATION','MCP_CAPABILITY')",
            name="ck_discovery_scopes_version",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    scope_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    rules: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    scope_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OperationRunModel(Base):
    __tablename__ = "operation_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_operation_runs_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_operation_runs_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "configuration_version"],
            [
                "layer1_catalog.source_configurations.tenant_id",
                "layer1_catalog.source_configurations.source_id",
                "layer1_catalog.source_configurations.version_number",
            ],
            name="fk_operation_runs_configuration",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "scope_version"],
            [
                "layer1_catalog.discovery_scopes.tenant_id",
                "layer1_catalog.discovery_scopes.source_id",
                "layer1_catalog.discovery_scopes.version_number",
            ],
            name="fk_operation_runs_scope",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "operation_type IN ('connection_test','discovery','index_document','classify_asset') "
            "AND state IN ('queued','starting','running','succeeded','partial_success','failed',"
            "'cancel_requested','cancelled','timed_out') "
            "AND dispatch_state IN ('pending','published','unconfirmed')",
            name="ck_operation_runs_states",
        ),
        CheckConstraint(
            "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
            "(operation_type IN ('connection_test','index_document','classify_asset') "
            "AND scope_version IS NULL)",
            name="ck_operation_runs_scope_version",
        ),
        CheckConstraint(
            "configuration_version > 0 AND (scope_version IS NULL OR scope_version > 0) "
            "AND dispatch_attempt_count >= 0 "
            "AND execution_attempt_count BETWEEN 0 AND 2 AND row_version > 0",
            name="ck_operation_runs_counters",
        ),
        CheckConstraint("deadline_at > created_at", name="ck_operation_runs_deadline"),
        CheckConstraint(
            "(state IN ('succeeded','partial_success') AND result_summary IS NOT NULL "
            "AND error_code IS NULL AND error_message IS NULL AND retryable IS NULL "
            "AND completed_at IS NOT NULL) OR "
            "(state NOT IN ('succeeded','partial_success') AND result_summary IS NULL)",
            name="ck_operation_runs_result",
        ),
        CheckConstraint(
            "(state = 'failed' AND error_code IS NOT NULL AND error_message IS NOT NULL "
            "AND retryable IS NOT NULL AND completed_at IS NOT NULL) OR state <> 'failed'",
            name="ck_operation_runs_failure",
        ),
        CheckConstraint(
            "state NOT IN ('queued','starting','running','cancel_requested') OR "
            "(result_summary IS NULL AND error_code IS NULL AND completed_at IS NULL)",
            name="ck_operation_runs_active",
        ),
        CheckConstraint(
            "state <> 'running' OR (execution_token IS NOT NULL AND started_at IS NOT NULL "
            "AND execution_attempt_count >= 1)",
            name="ck_operation_runs_claim",
        ),
        Index(
            "uq_operation_runs_active",
            "tenant_id",
            "source_id",
            "operation_type",
            unique=True,
            postgresql_where=text("state IN ('queued','starting','running','cancel_requested')"),
        ),
        Index("ix_operation_runs_tenant_source", "tenant_id", "source_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    operation_type: Mapped[str] = mapped_column(String(24), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    dispatch_state: Mapped[str] = mapped_column(String(16), nullable=False)
    configuration_version: Mapped[int] = mapped_column(Integer, nullable=False)
    scope_version: Mapped[int | None] = mapped_column(Integer)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    execution_token: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    dispatch_attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    execution_attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(String(256))
    retryable: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    row_version: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)


class OperationRequestModel(Base):
    __tablename__ = "operation_requests"
    __table_args__ = (
        PrimaryKeyConstraint(
            "tenant_id",
            "source_id",
            "operation_type",
            "idempotency_key",
            name="pk_operation_requests",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_operation_requests_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_operation_requests_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "operation_type IN ('connection_test','discovery','index_document','classify_asset')",
            name="ck_operation_requests_type",
        ),
    )

    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    operation_type: Mapped[str] = mapped_column(String(24), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DataAssetModel(Base):
    __tablename__ = "data_assets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_data_assets_tenant_id"),
        UniqueConstraint("tenant_id", "source_id", "id", name="uq_data_assets_tenant_source_id"),
        UniqueConstraint(
            "tenant_id",
            "source_id",
            "external_identity_fingerprint",
            name="uq_data_assets_external_identity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_data_assets_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "id", "current_metadata_version_id"],
            [
                "layer1_catalog.metadata_versions.tenant_id",
                "layer1_catalog.metadata_versions.source_id",
                "layer1_catalog.metadata_versions.asset_id",
                "layer1_catalog.metadata_versions.id",
            ],
            name="fk_data_assets_current_metadata",
            use_alter=True,
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "last_observed_run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_data_assets_last_observed_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "asset_type IN "
            "('TABLE','VIEW','PDF_DOCUMENT','API_OPERATION','MCP_RESOURCE','MCP_TOOL')",
            name="ck_data_assets_type",
        ),
        CheckConstraint(
            "observation_status IN ('ACTIVE','NOT_OBSERVED','DEPRECATED')",
            name="ck_data_assets_observation",
        ),
        CheckConstraint(
            "current_version_number > 0 AND row_version > 0",
            name="ck_data_assets_versions",
        ),
        CheckConstraint(
            "(asset_type <> 'PDF_DOCUMENT' AND current_validation_status IS NULL) OR "
            "(asset_type = 'PDF_DOCUMENT' AND current_validation_status IN "
            "('VALID','ENCRYPTED','INVALID','CORRUPTED','UNREADABLE'))",
            name="ck_data_assets_validation",
        ),
        CheckConstraint(
            "consecutive_missing_count >= 0 AND "
            "((asset_type = 'MCP_TOOL' AND current_tool_risk IN "
            "('READ_ONLY_CANDIDATE','SIDE_EFFECTING','UNKNOWN') "
            "AND current_execution_policy IN "
            "('DENY_AUTO_INVOKE','READ_ONLY_ALLOWED','HUMAN_APPROVAL_REQUIRED')) OR "
            "(asset_type <> 'MCP_TOOL' AND current_tool_risk IS NULL "
            "AND current_execution_policy IS NULL))",
            name="ck_data_assets_capability_state",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "observation_status_run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_data_assets_observation_status_run",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_data_assets_filters",
            "tenant_id",
            "source_id",
            "asset_type",
            "observation_status",
            "current_validation_status",
        ),
        Index(
            "ix_data_assets_tool_policy",
            "tenant_id",
            "current_tool_risk",
            "current_execution_policy",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    external_identity: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    external_identity_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(1024), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(16), nullable=False)
    observation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    current_metadata_version_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )
    current_version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    current_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_observed_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    current_validation_status: Mapped[str | None] = mapped_column(String(16))
    observation_status_run_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )
    observation_status_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    consecutive_missing_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_tool_risk: Mapped[str | None] = mapped_column(String(24))
    current_execution_policy: Mapped[str | None] = mapped_column(String(32))
    row_version: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)


class MetadataVersionModel(Base):
    __tablename__ = "metadata_versions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_metadata_versions_tenant_id"),
        UniqueConstraint(
            "tenant_id",
            "source_id",
            "asset_id",
            "id",
            name="uq_metadata_versions_tenant_asset_id",
        ),
        UniqueConstraint(
            "tenant_id", "asset_id", "version_number", name="uq_metadata_versions_number"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id"],
            [
                "layer1_catalog.data_assets.tenant_id",
                "layer1_catalog.data_assets.source_id",
                "layer1_catalog.data_assets.id",
            ],
            name="fk_metadata_versions_asset",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "creating_run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_metadata_versions_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id", "predecessor_version_id"],
            [
                "layer1_catalog.metadata_versions.tenant_id",
                "layer1_catalog.metadata_versions.source_id",
                "layer1_catalog.metadata_versions.asset_id",
                "layer1_catalog.metadata_versions.id",
            ],
            name="fk_metadata_versions_predecessor",
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("version_number > 0", name="ck_metadata_versions_number"),
        CheckConstraint(
            "fingerprint_algorithm IN ('legacy-layer1','sha256-jcs-f003-v1')",
            name="ck_metadata_versions_fingerprint_algorithm",
        ),
        Index("ix_metadata_versions_history", "tenant_id", "asset_id", "version_number"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    fingerprint_algorithm: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy-layer1"
    )
    predecessor_version_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    creating_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    canonical_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    structured_diff: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AssetIssueModel(Base):
    __tablename__ = "asset_issues"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_asset_issues_tenant_id"),
        Index(
            "uq_asset_issues_run_subject_code_location",
            "tenant_id",
            "run_id",
            "subject_fingerprint",
            "code",
            text("COALESCE(document_location, '')"),
            unique=True,
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_asset_issues_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_asset_issues_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id"],
            [
                "layer1_catalog.data_assets.tenant_id",
                "layer1_catalog.data_assets.source_id",
                "layer1_catalog.data_assets.id",
            ],
            name="fk_asset_issues_asset",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id", "asset_id", "metadata_version_id"],
            [
                "layer1_catalog.metadata_versions.tenant_id",
                "layer1_catalog.metadata_versions.source_id",
                "layer1_catalog.metadata_versions.asset_id",
                "layer1_catalog.metadata_versions.id",
            ],
            name="fk_asset_issues_metadata_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "severity IN ('WARNING','ERROR') AND subject_kind IN "
            "('DOCUMENT','API_OPERATION','MCP_RESOURCE','MCP_TEMPLATE','MCP_TOOL','RUN') "
            "AND "
            "code IN ('UNSUPPORTED_FILE_TYPE','MIME_MISMATCH','INVALID_PDF','ENCRYPTED_PDF',"
            "'CORRUPTED_PDF','FILE_TOO_LARGE','CHECKSUM_UNAVAILABLE','FILE_READ_ERROR',"
            "'FILE_DISAPPEARED_DURING_SCAN','OBJECT_CHANGED_DURING_SCAN',"
            "'DUPLICATE_OPERATION_ID','DUPLICATE_CAPABILITY_IDENTITY',"
            "'OPENAPI_REFERENCE_UNRESOLVED','OPENAPI_REFERENCE_BLOCKED',"
            "'OPENAPI_REFERENCE_CIRCULAR','OPENAPI_REFERENCE_BUDGET_EXCEEDED',"
            "'MCP_CAPABILITY_INVALID','MCP_LIST_INCOMPLETE','TOOL_SAFETY_UNKNOWN',"
            "'TOOL_SAFETY_CONFLICT')",
            name="ck_asset_issues_classification",
        ),
        CheckConstraint(
            "metadata_version_id IS NULL OR asset_id IS NOT NULL",
            name="ck_asset_issues_metadata_asset",
        ),
        Index("ix_asset_issues_filters", "tenant_id", "source_id", "run_id", "asset_id"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    metadata_version_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    canonical_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    path_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    subject_reference: Mapped[str] = mapped_column(String(4096), nullable=False)
    subject_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    document_location: Mapped[str | None] = mapped_column(String(2048))
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    safe_message: Mapped[str] = mapped_column(String(256), nullable=False)
    retryable: Mapped[bool | None] = mapped_column(Boolean)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentIndexModel(Base):
    __tablename__ = "document_indexes"
    __table_args__ = (
        PrimaryKeyConstraint("tenant_id", "document_asset_id", name="pk_document_indexes"),
        ForeignKeyConstraint(
            ["tenant_id", "document_asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_document_indexes_asset",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "source_id"],
            ["layer1_catalog.registered_sources.tenant_id", "layer1_catalog.registered_sources.id"],
            name="fk_document_indexes_source",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "document_role IN ('DATA_DICTIONARY','ERD','SRS','SYSTEM_DESIGN','API_SPEC',"
            "'SOP','GLOSSARY','OTHER','UNKNOWN') AND state IN "
            "('REGISTERED','PARSING','INDEXING','INDEXED','PARTIAL','FAILED',"
            "'SUPERSEDED','ARCHIVED')",
            name="ck_document_indexes_state",
        ),
    )

    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    document_asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    document_role: Mapped[str] = mapped_column(String(32), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    current_document_version_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    current_index_snapshot_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    last_index_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentVersionModel(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_document_versions_tenant_id"),
        UniqueConstraint(
            "tenant_id",
            "document_asset_id",
            "content_checksum",
            "indexing_policy_version",
            name="uq_document_versions_logical",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "document_asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_document_versions_asset",
            ondelete="RESTRICT",
        ),
        CheckConstraint("asset_version_number > 0", name="ck_document_versions_asset_version"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    document_asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    indexing_policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    parser_profile: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IndexSnapshotModel(Base):
    __tablename__ = "index_snapshots"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_index_snapshots_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "document_version_id"],
            ["layer1_catalog.document_versions.tenant_id", "layer1_catalog.document_versions.id"],
            name="fk_index_snapshots_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "state IN ('BUILDING','PUBLISHED','ABANDONED') AND chunk_count >= 0 "
            "AND warning_count >= 0 AND ((state = 'PUBLISHED' AND published_at IS NOT NULL) "
            "OR (state <> 'PUBLISHED' AND published_at IS NULL))",
            name="ck_index_snapshots_state",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    document_version_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False)
    lexical_profile: Mapped[str] = mapped_column(String(128), nullable=False)
    semantic_profile: Mapped[str] = mapped_column(String(128), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ParsedBlockModel(Base):
    __tablename__ = "parsed_blocks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_parsed_blocks_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "document_version_id"],
            ["layer1_catalog.document_versions.tenant_id", "layer1_catalog.document_versions.id"],
            name="fk_parsed_blocks_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint("ordinal >= 0", name="ck_parsed_blocks_ordinal"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    document_version_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    location: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    text_checksum: Mapped[str] = mapped_column(String(64), nullable=False)


class DocumentChunkModel(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_document_chunks_tenant_id"),
        UniqueConstraint(
            "document_version_id",
            "fingerprint",
            "snapshot_id",
            name="uq_document_chunks_fingerprint",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "document_version_id"],
            ["layer1_catalog.document_versions.tenant_id", "layer1_catalog.document_versions.id"],
            name="fk_document_chunks_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "snapshot_id"],
            ["layer1_catalog.index_snapshots.tenant_id", "layer1_catalog.index_snapshots.id"],
            name="fk_document_chunks_snapshot",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "position >= 0 AND source_asset_version > 0 AND "
            "state IN ('ACTIVE','SUPERSEDED','TOMBSTONED')",
            name="ck_document_chunks_state",
        ),
        Index(
            "ix_document_chunks_search_vector",
            "search_vector",
            postgresql_using="gin",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    document_version_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    source_asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    source_asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    location: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    parser_profile: Mapped[str] = mapped_column(String(128), nullable=False)
    chunker_profile: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    exact_terms: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    search_vector: Mapped[Any | None] = mapped_column(TSVECTOR)


class RetrievalRunModel(Base):
    __tablename__ = "retrieval_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_retrieval_runs_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "target_asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_retrieval_runs_target",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "target_asset_version > 0 AND access_filtered_count >= 0 AND "
            "retrieval_method IN ('HYBRID','LEXICAL_ONLY') AND status IN "
            "('SUCCEEDED','NO_RESULT','PARTIAL','ACCESS_FILTERED','FAILED')",
            name="ck_retrieval_runs_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    principal_id: Mapped[str] = mapped_column(String(128), nullable=False)
    target_asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    target_asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    retrieval_policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    query_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    retrieval_method: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    access_filtered_count: Mapped[int] = mapped_column(Integer, nullable=False)
    context_package_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ContextPackageModel(Base):
    __tablename__ = "context_packages"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_context_packages_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "retrieval_id"],
            ["layer1_catalog.retrieval_runs.tenant_id", "layer1_catalog.retrieval_runs.id"],
            name="fk_context_packages_retrieval",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    retrieval_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ClassificationRunModel(Base):
    __tablename__ = "classification_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_classification_runs_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "id"],
            ["layer1_catalog.operation_runs.tenant_id", "layer1_catalog.operation_runs.id"],
            name="fk_classification_runs_operation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_classification_runs_asset",
            ondelete="RESTRICT",
        ),
        CheckConstraint("asset_version > 0", name="ck_classification_runs_asset_version"),
        CheckConstraint(
            "mode IN ('RULE_ONLY','RULE_GLOSSARY','RULE_GLOSSARY_CONTEXT','FULL') AND "
            "effective_mode IN ('RULE_ONLY','RULE_GLOSSARY','RULE_GLOSSARY_CONTEXT','FULL')",
            name="ck_classification_runs_mode",
        ),
        CheckConstraint(
            "stage IN ('QUEUED','RULES_RUNNING','GLOSSARY_RUNNING','CONTEXT_READY','LLM_RUNNING',"
            "'VALIDATING','SUCCEEDED','PARTIAL_SUCCESS','NEEDS_MORE_CONTEXT','BLOCKED',"
            "'FAILED','CANCEL_REQUESTED','CANCELLED','TIMED_OUT')",
            name="ck_classification_runs_stage",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    degraded_execution: Mapped[bool] = mapped_column(Boolean, nullable=False)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(128), nullable=False)
    glossary_version: Mapped[str] = mapped_column(String(128), nullable=False)
    context_package_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    context_fingerprint: Mapped[str | None] = mapped_column(String(64))
    prompt_template_version: Mapped[str] = mapped_column(String(128), nullable=False)
    output_schema_version: Mapped[str] = mapped_column(String(128), nullable=False)
    llm_provider_profile: Mapped[str | None] = mapped_column(String(128))
    llm_model_version: Mapped[str | None] = mapped_column(String(128))
    expanded_retrieval_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    initiated_by: Mapped[str] = mapped_column(String(128), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RuleSignalModel(Base):
    __tablename__ = "rule_signals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_rule_signals_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint("target_level IN ('ASSET','FIELD')", name="ck_rule_signals_target"),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_rule_signals_score"),
    )

    signal_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(128), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(128), nullable=False)
    claim_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_level: Mapped[str] = mapped_column(String(16), nullable=False)
    target_field_path: Mapped[str | None] = mapped_column(String(256))
    proposed_value: Mapped[str] = mapped_column(String(1024), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GlossaryCandidateModel(Base):
    __tablename__ = "glossary_candidates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_glossary_candidates_run",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    term_id: Mapped[str | None] = mapped_column(String(128))
    term_name: Mapped[str | None] = mapped_column(String(256))
    term_version: Mapped[str | None] = mapped_column(String(64))
    match_method: Mapped[str] = mapped_column(String(32), nullable=False)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    constraint_status: Mapped[str] = mapped_column(String(16), nullable=False)
    snapshot_version: Mapped[str] = mapped_column(String(128), nullable=False)
    unmapped_text: Mapped[str | None] = mapped_column(String(256))


class SemanticClaimModel(Base):
    __tablename__ = "semantic_claims"
    __table_args__ = (
        UniqueConstraint("tenant_id", "claim_id", name="uq_semantic_claims_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_semantic_claims_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "verification_status IN ('UNVERIFIED','PROPOSED','BLOCKED')",
            name="ck_semantic_claims_verification",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_semantic_claims_confidence",
        ),
        CheckConstraint("target_level IN ('ASSET','FIELD')", name="ck_semantic_claims_target"),
    )

    claim_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    target_level: Mapped[str] = mapped_column(String(16), nullable=False)
    target_field_path: Mapped[str | None] = mapped_column(String(256))
    claim_type: Mapped[str] = mapped_column(String(32), nullable=False)
    proposed_value: Mapped[str] = mapped_column(String(1024), nullable=False)
    term_id: Mapped[str | None] = mapped_column(String(128))
    term_version: Mapped[str | None] = mapped_column(String(64))
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    conflict_severity: Mapped[str] = mapped_column(String(16), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(16), nullable=False)
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvidenceLinkModel(Base):
    __tablename__ = "evidence_links"
    __table_args__ = (
        PrimaryKeyConstraint("claim_id", "evidence_id", name="pk_evidence_links"),
        ForeignKeyConstraint(
            ["tenant_id", "claim_id"],
            ["layer1_catalog.semantic_claims.tenant_id", "layer1_catalog.semantic_claims.claim_id"],
            name="fk_evidence_links_claim",
            ondelete="RESTRICT",
        ),
    )

    claim_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    evidence_id: Mapped[str] = mapped_column(String(128), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    support_note: Mapped[str | None] = mapped_column(String(512))


class ConflictReportModel(Base):
    __tablename__ = "conflict_reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_conflict_reports_run",
            ondelete="RESTRICT",
        ),
    )

    conflict_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    left_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    right_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    left_value: Mapped[str] = mapped_column(String(1024), nullable=False)
    right_value: Mapped[str] = mapped_column(String(1024), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(256), nullable=False)
    suggested_route: Mapped[str] = mapped_column(String(32), nullable=False)


class SafetyDecisionModel(Base):
    __tablename__ = "safety_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_safety_decisions_run",
            ondelete="RESTRICT",
        ),
    )

    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    detector: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    cloud_llm_called: Mapped[bool] = mapped_column(Boolean, nullable=False)


class AnnotationProposalModel(Base):
    __tablename__ = "annotation_proposals"
    __table_args__ = (
        UniqueConstraint("tenant_id", "run_id", name="uq_annotation_proposals_run"),
        ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_annotation_proposals_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint("state IN ('PROPOSED','BLOCKED')", name="ck_annotation_proposals_state"),
    )

    proposal_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    summary_confidence: Mapped[float | None] = mapped_column(Float)
    llm_stage_status: Mapped[str] = mapped_column(String(32), nullable=False)
    route_recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    route_reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReviewTaskModel(Base):
    __tablename__ = "review_tasks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_review_tasks_tenant_id"),
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_review_tasks_idempotency"),
        ForeignKeyConstraint(
            ["tenant_id", "classification_run_id"],
            [
                "layer1_catalog.classification_runs.tenant_id",
                "layer1_catalog.classification_runs.id",
            ],
            name="fk_review_tasks_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_review_tasks_asset",
            ondelete="RESTRICT",
        ),
        CheckConstraint("version >= 1", name="ck_review_tasks_version"),
        CheckConstraint("asset_version > 0", name="ck_review_tasks_asset_version"),
        CheckConstraint("required_approval_count >= 1", name="ck_review_tasks_approvals"),
        CheckConstraint(
            "status IN ('PENDING','CLAIMED','MORE_CONTEXT','APPROVED','APPROVED_WITH_EDITS',"
            "'REJECTED','STALE','EXPIRED','CANCELLED')",
            name="ck_review_tasks_status",
        ),
        Index(
            "uq_review_tasks_active_bundle",
            "tenant_id",
            "asset_id",
            "asset_version",
            "input_fingerprint",
            "policy_version",
            "primary_reason_code",
            unique=True,
            postgresql_where=text("status IN ('PENDING','CLAIMED','MORE_CONTEXT')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    proposal_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    classification_run_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        nullable=False,
    )
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    review_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_codes: Mapped[Any] = mapped_column(JSONB, nullable=False)
    primary_reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    required_domain: Mapped[str | None] = mapped_column(String(128))
    required_role: Mapped[str] = mapped_column(String(32), nullable=False)
    required_approval_count: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    assignment_status: Mapped[str] = mapped_column(String(16), nullable=False)
    claimed_by: Mapped[str | None] = mapped_column(String(64))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sla_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sla_status: Mapped[str] = mapped_column(String(16), nullable=False)
    quorum_status: Mapped[str] = mapped_column(String(16), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    causation_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReviewAssignmentModel(Base):
    __tablename__ = "review_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "task_id"],
            ["layer1_catalog.review_tasks.tenant_id", "layer1_catalog.review_tasks.id"],
            name="fk_review_assignments_task",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    from_actor_id: Mapped[str | None] = mapped_column(String(64))
    to_actor_id: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(2000))
    task_version_after: Mapped[int] = mapped_column(Integer, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReviewDecisionModel(Base):
    __tablename__ = "review_decisions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_review_decisions_tenant_id"),
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_review_decisions_idempotency"),
        ForeignKeyConstraint(
            ["tenant_id", "task_id"],
            ["layer1_catalog.review_tasks.tenant_id", "layer1_catalog.review_tasks.id"],
            name="fk_review_decisions_task",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    task_version_seen: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(2000))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    quorum_status_after: Mapped[str] = mapped_column(String(16), nullable=False)
    publish_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReviewVoteModel(Base):
    __tablename__ = "review_votes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            ["layer1_catalog.review_decisions.tenant_id", "layer1_catalog.review_decisions.id"],
            name="fk_review_votes_decision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "task_id"],
            ["layer1_catalog.review_tasks.tenant_id", "layer1_catalog.review_tasks.id"],
            name="fk_review_votes_task",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    decision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FieldCorrectionModel(Base):
    __tablename__ = "field_corrections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            ["layer1_catalog.review_decisions.tenant_id", "layer1_catalog.review_decisions.id"],
            name="fk_field_corrections_decision",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    claim_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    field_path: Mapped[str] = mapped_column(String(128), nullable=False)
    old_value: Mapped[str] = mapped_column(String(4000), nullable=False)
    new_value: Mapped[str] = mapped_column(String(4000), nullable=False)
    reason: Mapped[str] = mapped_column(String(2000), nullable=False)
    controlled_ref: Mapped[str | None] = mapped_column(String(128))


class VerifiedAnnotationModel(Base):
    __tablename__ = "verified_annotations"
    __table_args__ = (
        PrimaryKeyConstraint("id", "annotation_version", name="pk_verified_annotations"),
        ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            ["layer1_catalog.review_decisions.tenant_id", "layer1_catalog.review_decisions.id"],
            name="fk_verified_annotations_decision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_verified_annotations_asset",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    annotation_version: Mapped[int] = mapped_column(Integer, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    target_level: Mapped[str] = mapped_column(String(16), nullable=False)
    field_name: Mapped[str | None] = mapped_column(String(256))
    annotation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    verified_value: Mapped[str] = mapped_column(String(4000), nullable=False)
    controlled_ref: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    proposal_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    claim_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    decision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    evidence_ids: Mapped[Any] = mapped_column(JSONB, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(128), nullable=False)
    effective: Mapped[bool] = mapped_column(Boolean, nullable=False)


class ReviewOutboxEventModel(Base):
    __tablename__ = "review_outbox_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "review_task_id"],
            ["layer1_catalog.review_tasks.tenant_id", "layer1_catalog.review_tasks.id"],
            name="fk_review_outbox_task",
            ondelete="RESTRICT",
        ),
    )

    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    review_task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    task_version: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[Any] = mapped_column(JSONB, nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    causation_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)


class PublishEligibilityModel(Base):
    __tablename__ = "publish_eligibility"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            ["layer1_catalog.review_decisions.tenant_id", "layer1_catalog.review_decisions.id"],
            name="fk_publish_eligibility_decision",
            ondelete="RESTRICT",
        ),
    )

    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    review_task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    decision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    verified_annotation_ids: Mapped[Any] = mapped_column(JSONB, nullable=False)
    eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)


class FeedbackRecordModel(Base):
    __tablename__ = "feedback_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "decision_id"],
            ["layer1_catalog.review_decisions.tenant_id", "layer1_catalog.review_decisions.id"],
            name="fk_feedback_records_decision",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    payload: Mapped[Any] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReverificationLinkModel(Base):
    __tablename__ = "reverification_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "previous_task_id"],
            ["layer1_catalog.review_tasks.tenant_id", "layer1_catalog.review_tasks.id"],
            name="fk_reverification_previous_task",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "new_task_id"],
            ["layer1_catalog.review_tasks.tenant_id", "layer1_catalog.review_tasks.id"],
            name="fk_reverification_new_task",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "previous_decision_id"],
            ["layer1_catalog.review_decisions.tenant_id", "layer1_catalog.review_decisions.id"],
            name="fk_reverification_previous_decision",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    previous_decision_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    new_task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PublicationModel(Base):
    __tablename__ = "publications"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_publications_tenant_id"),
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_publications_idempotency"),
        ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            ["layer1_catalog.data_assets.tenant_id", "layer1_catalog.data_assets.id"],
            name="fk_publications_asset",
            ondelete="RESTRICT",
        ),
        CheckConstraint("asset_version >= 1", name="ck_publications_asset_version"),
        CheckConstraint("desired_catalog_version >= 1", name="ck_publications_desired"),
        CheckConstraint("attempt_count >= 0", name="ck_publications_attempts"),
        CheckConstraint(
            "status IN ('PENDING','PUBLISHING','SUCCEEDED','RETRYING','FAILED',"
            "'CONFLICT','RECONCILIATION_REQUIRED')",
            name="ck_publications_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    desired_catalog_version: Mapped[int] = mapped_column(Integer, nullable=False)
    mapping_version: Mapped[str] = mapped_column(String(128), nullable=False)
    projection_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    catalog_ref: Mapped[str | None] = mapped_column(String(512))
    external_id: Mapped[str | None] = mapped_column(String(256))
    external_version: Mapped[str | None] = mapped_column(String(64))
    etag: Mapped[str | None] = mapped_column(String(128))
    processing_plan_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    processing_plan_version: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(64))
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    expected_asset_version: Mapped[int | None] = mapped_column(Integer)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PublicationAttemptModel(Base):
    __tablename__ = "publication_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            ["layer1_catalog.publications.tenant_id", "layer1_catalog.publications.id"],
            name="fk_publication_attempts_publication",
            ondelete="RESTRICT",
        ),
        CheckConstraint("attempt_number >= 1", name="ck_publication_attempts_number"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result: Mapped[str | None] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(64))
    retryable: Mapped[bool] = mapped_column(Boolean, nullable=False)


class CatalogProjectionModel(Base):
    __tablename__ = "catalog_projections"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "publication_id",
            "desired_catalog_version",
            name="uq_catalog_projections_version",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            ["layer1_catalog.publications.tenant_id", "layer1_catalog.publications.id"],
            name="fk_catalog_projections_publication",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    desired_catalog_version: Mapped[int] = mapped_column(Integer, nullable=False)
    catalog_fqn: Mapped[str] = mapped_column(String(512), nullable=False)
    mapping_version: Mapped[str] = mapped_column(String(128), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    body: Mapped[Any] = mapped_column(JSONB, nullable=False)


class CatalogReferenceModel(Base):
    __tablename__ = "catalog_references"
    __table_args__ = (
        UniqueConstraint("tenant_id", "catalog_fqn", name="uq_catalog_references_fqn"),
        ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            ["layer1_catalog.publications.tenant_id", "layer1_catalog.publications.id"],
            name="fk_catalog_references_publication",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    external_id: Mapped[str] = mapped_column(String(256), nullable=False)
    catalog_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    catalog_fqn: Mapped[str] = mapped_column(String(512), nullable=False)
    external_version: Mapped[str] = mapped_column(String(64), nullable=False)
    etag: Mapped[str] = mapped_column(String(128), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProcessingPlanModel(Base):
    __tablename__ = "processing_plans"
    __table_args__ = (
        PrimaryKeyConstraint(
            "processing_plan_id", "processing_plan_version", name="pk_processing_plans"
        ),
        CheckConstraint("processing_plan_version >= 1", name="ck_processing_plans_version"),
        CheckConstraint("schema_version = '1.0'", name="ck_processing_plans_schema"),
        CheckConstraint(
            "status IN ('DRAFT','READY','SUPERSEDED','BLOCKED','STALE')",
            name="ck_processing_plans_status",
        ),
    )

    processing_plan_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    processing_plan_version: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_version: Mapped[int] = mapped_column(Integer, nullable=False)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    trust_state: Mapped[str] = mapped_column(String(16), nullable=False)
    catalog_ref: Mapped[Any] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    plan_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_reference: Mapped[str] = mapped_column(String(1024), nullable=False)
    recommended_processors: Mapped[Any] = mapped_column(JSONB, nullable=False)


class PublicationOutboxEventModel(Base):
    __tablename__ = "publication_outbox_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            ["layer1_catalog.publications.tenant_id", "layer1_catalog.publications.id"],
            name="fk_publication_outbox_publication",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "state IN ('PENDING','CLAIMED','SENT','FAILED','DEAD_LETTER')",
            name="ck_publication_outbox_state",
        ),
    )

    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    payload: Mapped[Any] = mapped_column(JSONB, nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)


class ReconciliationReportModel(Base):
    __tablename__ = "reconciliation_reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "publication_id"],
            ["layer1_catalog.publications.tenant_id", "layer1_catalog.publications.id"],
            name="fk_reconciliation_reports_publication",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publication_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    internal_version: Mapped[int] = mapped_column(Integer, nullable=False)
    external_version: Mapped[str | None] = mapped_column(String(64))
    etag_stored: Mapped[str | None] = mapped_column(String(128))
    etag_seen: Mapped[str | None] = mapped_column(String(128))
    field_diff: Mapped[Any] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

