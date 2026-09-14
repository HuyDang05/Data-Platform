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
    ForeignKeyConstraint,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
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
        CheckConstraint("source_type = 'POSTGRESQL'", name="ck_registered_sources_type"),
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
            "version_number > 0 AND port BETWEEN 1 AND 65535",
            name="ck_source_configurations_values",
        ),
        CheckConstraint(
            "ssl_mode IN ('disable','prefer','require')",
            name="ck_source_configurations_ssl_mode",
        ),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    host: Mapped[str] = mapped_column(String(253), nullable=False)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    database_name: Mapped[str] = mapped_column(String(63), nullable=False)
    credential_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    ssl_mode: Mapped[str] = mapped_column(String(16), nullable=False)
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
        CheckConstraint("version_number > 0", name="ck_discovery_scopes_version"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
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
            "operation_type IN ('connection_test','discovery') "
            "AND state IN ('queued','running','succeeded','failed') "
            "AND dispatch_state IN ('pending','published','unconfirmed')",
            name="ck_operation_runs_states",
        ),
        CheckConstraint(
            "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
            "(operation_type = 'connection_test' AND scope_version IS NULL)",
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
            "(state = 'succeeded' AND result_summary IS NOT NULL AND error_code IS NULL "
            "AND error_message IS NULL AND retryable IS NULL AND completed_at IS NOT NULL) "
            "OR (state <> 'succeeded' AND result_summary IS NULL)",
            name="ck_operation_runs_result",
        ),
        CheckConstraint(
            "(state = 'failed' AND error_code IS NOT NULL AND error_message IS NOT NULL "
            "AND retryable IS NOT NULL AND completed_at IS NOT NULL) OR state <> 'failed'",
            name="ck_operation_runs_failure",
        ),
        CheckConstraint(
            "state NOT IN ('queued','running') OR "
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
            postgresql_where=text("state IN ('queued','running')"),
        ),
        Index("ix_operation_runs_tenant_source", "tenant_id", "source_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    operation_type: Mapped[str] = mapped_column(String(24), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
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
            "operation_type IN ('connection_test','discovery')",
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
        CheckConstraint("asset_type IN ('TABLE','VIEW')", name="ck_data_assets_type"),
        CheckConstraint(
            "observation_status IN ('ACTIVE','NOT_OBSERVED')",
            name="ck_data_assets_observation",
        ),
        CheckConstraint(
            "current_version_number > 0 AND row_version > 0",
            name="ck_data_assets_versions",
        ),
        Index("ix_data_assets_filters", "tenant_id", "source_id", "asset_type"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    external_identity: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    external_identity_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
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
        Index("ix_metadata_versions_history", "tenant_id", "asset_id", "version_number"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    predecessor_version_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    creating_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    canonical_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    structured_diff: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
