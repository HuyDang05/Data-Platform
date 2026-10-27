"""SQLAlchemy metadata owned exclusively by L2-M03."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, LargeBinary, MetaData, String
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


class CommandInboxRow(Base):
    __tablename__ = "m03_command_inbox"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    command_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    delivery_count: Mapped[int] = mapped_column(Integer, nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ExtractionSessionRow(Base):
    __tablename__ = "m03_extraction_sessions"
    __table_args__ = (
        Index(
            "uq_m03_session_effect",
            "organization_id",
            "semantic_effect_key",
            unique=True,
        ),
        Index("ix_m03_session_worker", "organization_id", "state", "deadline_at"),
    )
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    semantic_effect_key: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    checkpoint_reference_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))


class RawFileReceiptRow(Base):
    __tablename__ = "m03_raw_file_receipts"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    immutable_binding_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    next_offset: Mapped[int] = mapped_column(BigInteger, nullable=False)
    range_chain_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    sealed_sha256: Mapped[str | None] = mapped_column(String(64))
    content_key: Mapped[str] = mapped_column(String(256), nullable=False)


class UnitReceiptRow(Base):
    __tablename__ = "m03_unit_receipts"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    unit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    first_reading_order: Mapped[int] = mapped_column(BigInteger, nullable=False)
    last_reading_order: Mapped[int] = mapped_column(BigInteger, nullable=False)
    element_count: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    content_key: Mapped[str] = mapped_column(String(256), nullable=False)


class ElementIndexRow(Base):
    __tablename__ = "m03_element_index"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    reading_order: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    element_id: Mapped[str] = mapped_column(String(64), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    content_offset: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_length: Mapped[int] = mapped_column(BigInteger, nullable=False)
    element_checksum: Mapped[str] = mapped_column(String(64), nullable=False)


class CheckpointRow(Base):
    __tablename__ = "m03_extraction_checkpoints"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    checkpoint_reference_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True), primary_key=True
    )
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    prior_checkpoint_reference_id: Mapped[UUID | None] = mapped_column(PostgreSQLUUID(as_uuid=True))
    source_binding_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_file_identity_digest: Mapped[str | None] = mapped_column(String(64))
    parser_policy_digest: Mapped[str | None] = mapped_column(String(64))
    phase: Mapped[str] = mapped_column(String(24), nullable=False)
    position_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    position_primary: Mapped[int] = mapped_column(BigInteger, nullable=False)
    position_secondary: Mapped[int | None] = mapped_column(BigInteger)
    unit_batch_id: Mapped[str | None] = mapped_column(String(64))
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    committed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DocumentVersionRow(Base):
    __tablename__ = "m03_document_versions"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    raw_file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    parser_policy_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    output_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    root_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    element_count: Mapped[int] = mapped_column(Integer, nullable=False)
    completeness: Mapped[str] = mapped_column(String(16), nullable=False)
    sealed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RootRow(Base):
    __tablename__ = "m03_sealed_roots"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    root_checksum: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    content_key: Mapped[str] = mapped_column(String(256), nullable=False)
    canonical_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sealed: Mapped[bool] = mapped_column(Boolean, nullable=False)


class StatusOutboxRow(Base):
    __tablename__ = "m03_status_outbox"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True)
    command_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), nullable=False)
    payload: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ContentStagingRow(Base):
    __tablename__ = "m03_content_staging"
    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    content_key: Mapped[str] = mapped_column(String(256), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    linked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    cleanup_eligible_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


__all__ = ["LAYER2_SCHEMA", "Base"]
