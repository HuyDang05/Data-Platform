"""SQLAlchemy mappings for the seven M01-owned tables."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

LAYER1_SCHEMA = "layer1_integration"


class Base(DeclarativeBase):
    metadata = MetaData(
        schema=LAYER1_SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        },
    )


class SourceRow(Base):
    __tablename__ = "m01_sources"
    __table_args__ = (
        UniqueConstraint("organization_id", "source_key", name="source_key_per_org"),
        CheckConstraint("row_version > 0", name="positive_row_version"),
        CheckConstraint(
            "lifecycle IN ('DRAFT','ACTIVE','DISABLED','ARCHIVED')",
            name="source_lifecycle",
        ),
        Index("ix_m01_sources_cursor", "organization_id", "created_at", "source_id"),
        Index("ix_m01_sources_type", "organization_id", "source_type"),
        Index("ix_m01_sources_lifecycle", "organization_id", "lifecycle"),
        Index(
            "ix_m01_sources_owners",
            "organization_id",
            "technical_owner_id",
            "business_owner_id",
        ),
    )

    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_key: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    technical_owner_id: Mapped[str] = mapped_column(String(128), nullable=False)
    business_owner_id: Mapped[str | None] = mapped_column(String(128))
    lifecycle: Mapped[str] = mapped_column(String(16), nullable=False)
    published_config_version_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    row_version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ConfigVersionRow(Base):
    __tablename__ = "m01_source_config_versions"
    __table_args__ = (
        UniqueConstraint("organization_id", "source_id", "version_no", name="config_sequence"),
        ForeignKeyConstraint(
            ["source_id"], [f"{LAYER1_SCHEMA}.m01_sources.source_id"], name="config_source"
        ),
        CheckConstraint("version_no >= 1", name="positive_version"),
        CheckConstraint(
            "status IN ('DRAFT','VALIDATED','PUBLISHED','SUPERSEDED','REJECTED')",
            name="config_lifecycle",
        ),
        Index(
            "uq_m01_one_published_config",
            "source_id",
            unique=True,
            postgresql_where=text("status = 'PUBLISHED'"),
        ),
    )

    config_version_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    endpoint: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    scope: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    credential_ref_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    credential_type: Mapped[str] = mapped_column(String(64), nullable=False)
    credential_revision: Mapped[str] = mapped_column(String(128), nullable=False)
    tls_profile_ref: Mapped[str | None] = mapped_column(String(128))
    adapter_pin: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    discovery_policy: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    canonical_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    change_summary: Mapped[str] = mapped_column(String(500), nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    validation_fact_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    discovery_fact_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))


class CommandReceiptRow(Base):
    __tablename__ = "m01_command_receipts"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "command_kind", "idempotency_key", name="command_idempotency"
        ),
        Index("ix_m01_receipts_expiry", "expires_at"),
    )

    receipt_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    command_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result_etag: Mapped[str | None] = mapped_column(String(128))
    result_location: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AuditEventRow(Base):
    __tablename__ = "m01_source_audit_events"
    __table_args__ = (
        Index("ix_m01_audit_source_time", "organization_id", "source_id", "occurred_at"),
    )

    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    principal_id: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    before_hash: Mapped[str | None] = mapped_column(String(64))
    after_hash: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(500))
    safe_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    request_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OutboxEventRow(Base):
    __tablename__ = "m01_source_outbox_events"
    __table_args__ = (
        CheckConstraint("attempts >= 0", name="nonnegative_attempts"),
        Index("ix_m01_outbox_dispatch", "delivery_state", "next_attempt_at", "occurred_at"),
    )

    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    config_version_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    request_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    causation_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivery_state: Mapped[str] = mapped_column(String(16), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    leased_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ArchiveConfirmationRow(Base):
    __tablename__ = "m01_archive_confirmations"
    __table_args__ = (Index("ix_m01_confirmation_lookup", "organization_id", "source_id"),)

    confirmation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    token_digest: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    issued_by: Mapped[str] = mapped_column(String(128), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_by: Mapped[str | None] = mapped_column(String(128))


class HealthProjectionRow(Base):
    __tablename__ = "m01_source_health_projections"

    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    observed_health: Mapped[str] = mapped_column(String(16), nullable=False)
    upstream_revision: Mapped[str] = mapped_column(String(128), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoke_outcome_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    revoke_intent_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    revoke_status: Mapped[str | None] = mapped_column(String(16))
    revoke_correlation_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    revoke_occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
