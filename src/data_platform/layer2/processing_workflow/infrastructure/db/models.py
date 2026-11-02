"""SQLAlchemy mappings owned exclusively by L2-M01."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

LAYER2_SCHEMA = "layer2_processing"


class Base(DeclarativeBase):
    metadata = MetaData(
        schema=LAYER2_SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        },
    )


class InboxRecordRow(Base):
    __tablename__ = "m01_inbox_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "event_id", name="inbox_event_per_org"),
        Index("ix_m01_inbox_semantic", "organization_id", "semantic_intake_key"),
    )
    inbox_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    event_version: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    semantic_intake_key: Mapped[str] = mapped_column(String(64), nullable=False)
    delivery_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(128))
    processing_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    first_received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class SemanticIntakeKeyRow(Base):
    __tablename__ = "m01_semantic_intake_keys"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    semantic_intake_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    contract_major: Mapped[int] = mapped_column(Integer, nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    config_version_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    manifest_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    manifest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    original_run_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False, unique=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProcessingRunRow(Base):
    __tablename__ = "m01_processing_runs"
    __table_args__ = (
        Index("ix_m01_runs_tenant_state", "organization_id", "state", "updated_at"),
        Index(
            "uq_m01_original_semantic",
            "organization_id",
            "semantic_intake_key",
            unique=True,
            postgresql_where=text("run_kind = 'ORIGINAL'"),
        ),
    )
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    semantic_intake_key: Mapped[str] = mapped_column(String(64), nullable=False)
    root_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    replay_of_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    snapshot_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts_consumed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class WorkflowSnapshotRow(Base):
    __tablename__ = "m01_workflow_snapshots"
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    policy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_attempts_per_step: Mapped[int] = mapped_column(Integer, nullable=False)
    max_total_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    sealed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class SnapshotAssetRow(Base):
    __tablename__ = "m01_snapshot_assets"
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    asset_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    data_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(256))
    provider_version: Mapped[str] = mapped_column(String(512), nullable=False)
    route: Mapped[str] = mapped_column(String(16), nullable=False)


class SnapshotNodeRow(Base):
    __tablename__ = "m01_snapshot_nodes"
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    node_key: Mapped[str] = mapped_column(String(256), primary_key=True)
    asset_key: Mapped[str] = mapped_column(String(128), nullable=False)
    target_module: Mapped[str] = mapped_column(String(16), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    activation_mode: Mapped[str] = mapped_column(String(16), nullable=False)


class SnapshotEdgeRow(Base):
    __tablename__ = "m01_snapshot_edges"
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    predecessor_node_key: Mapped[str] = mapped_column(String(256), primary_key=True)
    successor_node_key: Mapped[str] = mapped_column(String(256), primary_key=True)


class StepRunRow(Base):
    __tablename__ = "m01_step_runs"
    __table_args__ = (
        UniqueConstraint("run_id", "node_key", name="step_node_per_run"),
        Index("ix_m01_steps_ready", "organization_id", "state", "lease_expires_at"),
    )
    step_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    node_key: Mapped[str] = mapped_column(String(256), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), nullable=False)
    lease_owner: Mapped[str | None] = mapped_column(String(128))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checkpoint_reference_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    effect_receipt_id: Mapped[str | None] = mapped_column(String(64))
    terminal_reason_code: Mapped[str | None] = mapped_column(String(64))
    blocked_by_step_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class CheckpointReferenceRow(Base):
    __tablename__ = "m01_checkpoint_references"
    checkpoint_reference_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), primary_key=True
    )
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    owner_module: Mapped[str] = mapped_column(String(16), nullable=False)
    checkpoint_version: Mapped[str] = mapped_column(String(16), nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(256), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class StepArtifactLinkRow(Base):
    __tablename__ = "m01_step_artifact_links"
    step_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    artifact_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_version: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class StepEvidenceLinkRow(Base):
    __tablename__ = "m01_step_evidence_links"
    step_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    evidence_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uri: Mapped[str] = mapped_column(String(2048), nullable=False)


class ControlCommandRow(Base):
    __tablename__ = "m01_control_commands"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    command_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    expected_revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    outcome_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    resulting_revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class CommandDeliveryRow(Base):
    __tablename__ = "m01_command_deliveries"
    delivery_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    command_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False, unique=True
    )
    step_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    command_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    publish_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    domain_payload: Mapped[bytes | None] = mapped_column(LargeBinary)


class EffectReceiptLinkRow(Base):
    __tablename__ = "m01_effect_receipt_links"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    receipt_id: Mapped[str] = mapped_column(String(64), nullable=False)
    producer_module: Mapped[str | None] = mapped_column(String(16))
    command_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OrchestrationDecisionRow(Base):
    __tablename__ = "m01_orchestration_decisions"
    decision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    step_run_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(128))
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    causation_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))


__all__ = ["LAYER2_SCHEMA", "Base"]
