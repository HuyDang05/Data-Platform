"""Foundation-owned SQLAlchemy persistence mappings."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from data_platform.foundation.infrastructure.db.session import Base


class SmokeState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


class DispatchState(StrEnum):
    PENDING = "pending"
    PUBLISHED = "published"
    UNCONFIRMED = "unconfirmed"


class AuditResult(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"
    FAILED = "failed"


class SmokeRun(Base):
    """Durable source of truth for the diagnostic background workflow."""

    __tablename__ = "smoke_runs"
    __table_args__ = (
        UniqueConstraint(
            "environment_id",
            "tenant_id",
            "actor_id",
            "idempotency_key",
            name="uq_smoke_runs_scoped_idempotency",
        ),
        CheckConstraint(
            "state IN ('queued','running','succeeded','failed','timed_out') "
            "AND dispatch_state IN ('pending','published','unconfirmed')",
            name="ck_smoke_runs_states",
        ),
        CheckConstraint(
            "dispatch_attempt_count >= 0 AND execution_attempt_count >= 0 AND row_version > 0",
            name="ck_smoke_runs_counters",
        ),
        CheckConstraint("deadline_at > created_at", name="ck_smoke_runs_deadline"),
        CheckConstraint(
            "(state = 'succeeded' AND result_payload IS NOT NULL AND error_code IS NULL "
            "AND error_message IS NULL AND retryable IS NULL AND completed_at IS NOT NULL) "
            "OR (state <> 'succeeded' AND result_payload IS NULL)",
            name="ck_smoke_runs_result_consistency",
        ),
        CheckConstraint(
            "(state IN ('failed','timed_out') AND error_code IS NOT NULL "
            "AND error_message IS NOT NULL AND retryable IS NOT NULL AND completed_at IS NOT NULL) "
            "OR state NOT IN ('failed','timed_out')",
            name="ck_smoke_runs_failure_consistency",
        ),
        CheckConstraint(
            "state NOT IN ('queued','running') OR "
            "(result_payload IS NULL AND completed_at IS NULL)",
            name="ck_smoke_runs_active_consistency",
        ),
        CheckConstraint(
            "state <> 'running' OR (execution_token IS NOT NULL "
            "AND execution_attempt_count >= 1 AND started_at IS NOT NULL)",
            name="ck_smoke_runs_running_consistency",
        ),
        Index(
            "ix_smoke_runs_scoped_lookup",
            "environment_id",
            "tenant_id",
            "id",
            "state",
        ),
        Index("ix_smoke_runs_reconciliation", "state", "deadline_at"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    producer: Mapped[str] = mapped_column(String(64), nullable=False)
    environment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    dispatch_state: Mapped[str] = mapped_column(String(16), nullable=False)
    dispatch_attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    execution_attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    execution_token: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    result_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(String(256))
    retryable: Mapped[bool | None] = mapped_column(Boolean)
    build_version: Mapped[str] = mapped_column(String(32), nullable=False)
    source_revision: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retained_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    row_version: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)


class AuditEvent(Base):
    """Append-only security and operational audit fact."""

    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint("result IN ('allowed','denied','failed')", name="ck_audit_events_result"),
        Index("ix_audit_events_scoped_time", "environment_id", "tenant_id", "occurred_at"),
    )

    id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    environment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tenant_id: Mapped[str | None] = mapped_column(String(64))
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    build_version: Mapped[str] = mapped_column(String(32), nullable=False)
