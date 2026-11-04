"""Tenant-first Wave 4 artifact catalog, publication and operations metadata."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase

LAYER2_SCHEMA = "layer2_processing"


class Base(DeclarativeBase):
    metadata = MetaData(schema=LAYER2_SCHEMA)


ARTIFACT_CATALOG = Table(
    "w4_artifact_catalog",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("catalog_id", String(64), primary_key=True),
    Column("idempotency_key", String(64), nullable=False),
    Column("artifact_id", String(36), nullable=False),
    Column("artifact_kind", String(64), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("producer_module", String(16), nullable=False),
    Column("lifecycle_state", String(32), nullable=False),
    Column("publication_state", String(48), nullable=False),
    Column("plaintext_checksum", String(64), nullable=False),
    Column("plaintext_size", BigInteger, nullable=False),
    Column("ciphertext_checksum", String(64), nullable=False),
    Column("media_type", String(255), nullable=False),
    Column("storage_reference", String(2048), nullable=False),
    Column("encryption_mode", String(64), nullable=False),
    Column("encryption_key_version", String(64), nullable=False),
    Column("safe_metadata", LargeBinary, nullable=False),
    Column("retention_class", String(32), nullable=False),
    Column("reference_count", Integer, nullable=False, default=0),
    Column("failure_code", String(128), nullable=True),
    Column("revision", BigInteger, nullable=False, default=0),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("committed_at", DateTime(timezone=True), nullable=True),
    Column("visible_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("organization_id", "idempotency_key", name="uq_w4_artifact_idempotency"),
    UniqueConstraint(
        "organization_id",
        "artifact_id",
        "artifact_version",
        name="uq_w4_artifact_logical_version",
    ),
    CheckConstraint("plaintext_size >= 0", name="ck_w4_artifact_size"),
    CheckConstraint("reference_count >= 0", name="ck_w4_artifact_references"),
    Index("ix_w4_artifact_reconcile", "organization_id", "lifecycle_state", "created_at"),
    Index("ix_w4_artifact_retention", "organization_id", "retention_class", "created_at"),
)

PUBLICATION_OUTBOX = Table(
    "w4_publication_outbox",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("event_id", String(64), primary_key=True),
    Column("catalog_id", String(64), nullable=False),
    Column("handoff_id", String(64), nullable=False),
    Column("contract_version", String(16), nullable=False),
    Column("safe_payload", LargeBinary, nullable=False),
    Column("state", String(24), nullable=False),
    Column("attempts", Integer, nullable=False, default=0),
    Column("next_attempt_at", DateTime(timezone=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("acknowledged_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("organization_id", "handoff_id", name="uq_w4_outbox_handoff"),
    Index("ix_w4_outbox_dispatch", "state", "next_attempt_at", "created_at"),
)

PUBLICATION_ACKNOWLEDGEMENTS = Table(
    "w4_publication_acknowledgements",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("acknowledgement_id", String(64), primary_key=True),
    Column("handoff_id", String(64), nullable=False),
    Column("consumer_id", String(128), nullable=False),
    Column("accepted", Boolean, nullable=False),
    Column("reason_code", String(128), nullable=False),
    Column("acknowledged_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("organization_id", "handoff_id", "consumer_id", name="uq_w4_ack_consumer"),
)

RECONCILIATION_ANOMALIES = Table(
    "w4_reconciliation_anomalies",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("anomaly_id", String(64), primary_key=True),
    Column("catalog_id", String(64), nullable=True),
    Column("anomaly_code", String(128), nullable=False),
    Column("state", String(24), nullable=False),
    Column("safe_detail", String(512), nullable=False),
    Column("detected_at", DateTime(timezone=True), nullable=False),
    Column("resolved_at", DateTime(timezone=True), nullable=True),
    Index("ix_w4_anomaly_open", "organization_id", "state", "detected_at"),
)

BACKUP_MANIFESTS = Table(
    "w4_backup_manifests",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("backup_id", String(64), primary_key=True),
    Column("manifest_checksum", String(64), nullable=False),
    Column("artifact_count", Integer, nullable=False),
    Column("safe_manifest", LargeBinary, nullable=False),
    Column("state", String(24), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("verified_at", DateTime(timezone=True), nullable=True),
)

OPERATION_AUDIT = Table(
    "w4_operation_audit",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("operation_id", String(64), primary_key=True),
    Column("idempotency_key", String(128), nullable=False),
    Column("actor_id", String(128), nullable=False),
    Column("action", String(64), nullable=False),
    Column("safe_result", LargeBinary, nullable=False),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("organization_id", "idempotency_key", name="uq_w4_operation_idempotency"),
    Index("ix_w4_operation_audit", "organization_id", "recorded_at"),
)


__all__ = [
    "ARTIFACT_CATALOG",
    "BACKUP_MANIFESTS",
    "OPERATION_AUDIT",
    "PUBLICATION_ACKNOWLEDGEMENTS",
    "PUBLICATION_OUTBOX",
    "RECONCILIATION_ANOMALIES",
    "Base",
]
