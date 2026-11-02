"""SQLAlchemy metadata owned exclusively by L2-M02."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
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
            "pk": "pk_%(table_name)s",
        },
    )


class Wave1Base(DeclarativeBase):
    """Metadata introduced after the immutable l2m02_0001 revision."""

    metadata = MetaData(schema=LAYER2_SCHEMA)


class CommandInboxRow(Base):
    __tablename__ = "m02_command_inbox"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    command_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    delivery_count: Mapped[int] = mapped_column(Integer, nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IngestionSessionRow(Base):
    __tablename__ = "m02_ingestion_sessions"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "semantic_effect_key",
            "source_binding_digest",
            name="m02_session_effect_binding",
        ),
        Index("ix_m02_sessions_worker", "organization_id", "state", "deadline_at"),
    )
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    step_run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    snapshot_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), nullable=False)
    source_binding_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    config_version_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    manifest_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    manifest_version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    asset_id: Mapped[str] = mapped_column(String(128), nullable=False)
    adapter_key: Mapped[str] = mapped_column(String(128), nullable=False)
    adapter_version: Mapped[str] = mapped_column(String(64), nullable=False)
    adapter_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_asset_id: Mapped[str] = mapped_column(String(512), nullable=False)
    provider_version: Mapped[str] = mapped_column(String(512), nullable=False)
    data_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    read_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    ordering_version: Mapped[str] = mapped_column(String(64), nullable=False)
    bson_format_version: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    current_fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False)
    current_checkpoint_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    terminal_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BatchReceiptRow(Base):
    __tablename__ = "m02_batch_receipts"
    __table_args__ = (
        UniqueConstraint("organization_id", "session_id", "sequence", name="m02_batch_position"),
        UniqueConstraint("organization_id", "semantic_batch_key", name="m02_semantic_batch"),
    )
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    batch_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    semantic_batch_key: Mapped[str] = mapped_column(String(64), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(64), nullable=False)
    input_cursor_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    next_cursor_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    content_key: Mapped[str] = mapped_column(String(64), nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    format_version: Mapped[str] = mapped_column(String(64), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_bson_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    canonical_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_observed_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_observed_to: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CollectionRootRow(Wave1Base):
    __tablename__ = "m02_collection_roots"
    __table_args__ = (
        UniqueConstraint("organization_id", "session_id", name="m02_collection_session"),
    )
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    root_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    root_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    page_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_record_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_canonical_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    first_page_sequence: Mapped[int | None] = mapped_column(BigInteger)
    last_page_sequence: Mapped[int | None] = mapped_column(BigInteger)
    source_observed_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_observed_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terminal_checkpoint_reference_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), nullable=False
    )
    format_version: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    sealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CollectionPageRow(Wave1Base):
    __tablename__ = "m02_collection_pages"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "root_reference_id",
            "batch_reference_id",
            name="m02_collection_page_artifact",
        ),
    )
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    root_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    sequence: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    batch_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    batch_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    canonical_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)


class RawEnvelopeIndexRow(Base):
    __tablename__ = "m02_raw_envelope_index"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    batch_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    record_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    typed_id_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    content_offset: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_length: Mapped[int] = mapped_column(BigInteger, nullable=False)


class IngestionCheckpointRow(Base):
    __tablename__ = "m02_ingestion_checkpoints"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    checkpoint_reference_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), primary_key=True
    )
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    prior_checkpoint_reference_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    opaque_cursor: Mapped[str | None] = mapped_column(Text)
    cursor_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    binding_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    batch_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    is_terminal: Mapped[bool] = mapped_column(Boolean, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    committed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReadObservationRow(Base):
    __tablename__ = "m02_read_observations"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    batch_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    provider_version: Mapped[str] = mapped_column(String(512), nullable=False)
    published_scope_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    observation_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    observation_boundary: Mapped[str] = mapped_column(String(2048), nullable=False)
    source_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_bson_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    read_policy_version: Mapped[str] = mapped_column(String(64), nullable=False)


class SchemaDriftObservationRow(Base):
    __tablename__ = "m02_schema_drift_observations"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    batch_reference_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    drift_class: Mapped[str] = mapped_column(String(32), nullable=False)
    field_path: Mapped[str | None] = mapped_column(String(1024))
    field_path_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    prior_type_signature: Mapped[str | None] = mapped_column(String(256))
    current_type_signature: Mapped[str | None] = mapped_column(String(256))
    affected_record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    first_ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    last_ordinal: Mapped[int] = mapped_column(Integer, nullable=False)


class StatusOutboxRow(Base):
    __tablename__ = "m02_status_outbox"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    payload: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ContentStagingRow(Base):
    __tablename__ = "m02_content_staging"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    content_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    staged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    linked_batch_reference_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    cleanup_eligible_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)


__all__ = ["LAYER2_SCHEMA", "Base", "Wave1Base"]
