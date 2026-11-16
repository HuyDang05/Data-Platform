"""Safe metadata tables owned exclusively by L2-M04."""

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    LargeBinary,
    MetaData,
    String,
    Table,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.schema import SchemaItem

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


class Wave2Base(DeclarativeBase):
    metadata = MetaData(
        schema=LAYER2_SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        },
    )


def _safe_table(name: str, *, payload: bool = True) -> Table:
    columns: list[SchemaItem] = [
        Column("organization_id", String(64), primary_key=True),
        Column("identity", String(128), primary_key=True),
        Column("session_id", String(36), nullable=True, index=True),
        Column("state", String(32), nullable=False, default="ACTIVE"),
        Column("checksum", String(64), nullable=False),
        Column("revision", BigInteger, nullable=False, default=0),
        Column("created_at", DateTime(timezone=True), nullable=False),
    ]
    if payload:
        columns.append(Column("safe_payload", LargeBinary, nullable=True))
    return Table(name, Base.metadata, *columns)


def _wave2_table(name: str) -> Table:
    return Table(
        name,
        Wave2Base.metadata,
        Column("organization_id", String(64), primary_key=True),
        Column("identity", String(128), primary_key=True),
        Column("session_id", String(36), nullable=True, index=True),
        Column("state", String(32), nullable=False, default="ACTIVE"),
        Column("checksum", String(64), nullable=False),
        Column("revision", BigInteger, nullable=False, default=0),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("safe_payload", LargeBinary, nullable=True),
    )


COMMAND_INBOX = _safe_table("m04_command_inbox")
SESSIONS = _safe_table("m04_sessions")
SESSIONS.append_column(Column("semantic_effect_key", String(64), nullable=True, index=True))
POLICY_VERSIONS = _safe_table("m04_policy_versions")
POLICY_ASSIGNMENTS = _wave2_table("m04_policy_assignments")
POLICY_HISTORY = _wave2_table("m04_policy_history")
CANONICAL_SCHEMAS = _wave2_table("m04_canonical_schemas")
SCHEMA_BASELINES = _wave2_table("m04_schema_baselines")
SCHEMA_BASELINE_CANDIDATES = _wave2_table("m04_schema_baseline_candidates")
INPUT_RECEIPTS = _safe_table("m04_input_receipts")
UNIT_RECEIPTS = _safe_table("m04_unit_receipts")
FIELD_INDEX = _safe_table("m04_field_index")
TRANSFORMATION_EVENTS = _safe_table("m04_transformation_events")
LINEAGE_EDGES = _safe_table("m04_lineage_edges")
VALIDATION_OBSERVATIONS = _safe_table("m04_validation_observations")
VALIDATION_OBSERVATIONS.append_column(
    Column("run_id", String(36), nullable=False, index=True)
)
VALIDATION_OBSERVATIONS.append_column(
    Column("source_id", String(128), nullable=False, index=True)
)
VALIDATION_OBSERVATIONS.append_column(
    Column("asset_id", String(128), nullable=False, index=True)
)
VALIDATION_OBSERVATIONS.append_column(
    Column("severity", String(16), nullable=False, index=True)
)
DUPLICATE_GROUPS = _safe_table("m04_duplicate_groups")
DUPLICATE_MEMBERS = _wave2_table("m04_duplicate_members")
REJECTED_RECORDS = _wave2_table("m04_rejected_records")
CHECKPOINTS = _safe_table("m04_checkpoints")
OUTPUTS = _safe_table("m04_outputs")
OUTPUTS.append_column(Column("lineage_key", String(64), nullable=False, index=True))
OUTPUTS.append_column(
    Column("policy_binding_digest", String(64), nullable=False, index=True)
)
OUTPUTS.append_column(Column("output_id", String(64), nullable=False, index=True))
OUTPUTS.append_column(Column("output_version", BigInteger, nullable=False))
BATCH_RECEIPTS = _safe_table("m04_batch_receipts")
BATCH_PAGES = _safe_table("m04_batch_pages")
STATUS_OUTBOX = _safe_table("m04_status_outbox", payload=True)
CONTENT_STAGING = _safe_table("m04_content_staging")

__all__ = ["LAYER2_SCHEMA", "Base"]
