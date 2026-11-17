"""Organization-scoped SQLAlchemy metadata owned exclusively by L2-M06."""

from sqlalchemy import BigInteger, Column, DateTime, Index, LargeBinary, MetaData, String, Table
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


def _safe_table(name: str) -> Table:
    columns: list[SchemaItem] = [
        Column("organization_id", String(64), primary_key=True),
        Column("identity", String(512), primary_key=True),
        Column("session_id", String(128), nullable=True),
        Column("state", String(32), nullable=False),
        Column("checksum", String(64), nullable=False),
        Column("revision", BigInteger, nullable=False, default=0),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("safe_payload", LargeBinary, nullable=True),
        Index(f"ix_m06_{name}_session", "organization_id", "session_id"),
        Index(f"ix_m06_{name}_state", "organization_id", "state"),
    ]
    return Table(f"m06_{name}", Base.metadata, *columns)


for _name in (
    "command_inbox",
    "effects",
    "sessions",
    "work_units",
    "artifacts",
    "artifact_heads",
    "evidence_bindings",
    "conflicts",
    "invocations",
    "checkpoints",
    "batches",
    "batch_pages",
    "review_requirements",
    "review_receipts",
    "status_outbox",
    "review_outbox",
    "batch_outbox",
    # l2w5_0001: approved registry bindings and small derived values.
    "registry",
    "payloads",
):
    globals()[_name.upper()] = _safe_table(_name)


__all__ = ["LAYER2_SCHEMA", "Base"]
