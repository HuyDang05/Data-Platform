"""Organization-scoped SQLAlchemy metadata owned exclusively by L2-M07."""

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    Index,
    LargeBinary,
    MetaData,
    String,
    Table,
    UniqueConstraint,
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
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "pk": "pk_%(table_name)s",
        },
    )


def _owned_table(name: str) -> Table:
    columns: list[SchemaItem] = [
        Column("organization_id", String(64), primary_key=True),
        Column("identity", String(512), primary_key=True),
        Column("aggregate_id", String(128), nullable=True),
        Column("state", String(48), nullable=False),
        Column("checksum", String(64), nullable=False),
        Column("revision", BigInteger, nullable=False, default=0),
        Column("fence", BigInteger, nullable=False, default=1),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("safe_payload", LargeBinary, nullable=True),
        CheckConstraint("revision >= 0", name=f"{name}_revision_nonnegative"),
        CheckConstraint("fence >= 1", name=f"{name}_fence_positive"),
        UniqueConstraint("organization_id", "identity", name=f"uq_m07_{name}_tenant_identity"),
        Index(f"ix_m07_{name}_aggregate", "organization_id", "aggregate_id"),
        Index(f"ix_m07_{name}_state", "organization_id", "state"),
    ]
    return Table(f"m07_{name}", Base.metadata, *columns)


for _name in (
    "sessions",
    "chunk_sets",
    "chunks",
    "citations",
    "links",
    "exclusions",
    "embedding_jobs",
    "descriptors",
    "vector_shards",
    "cache_entries",
    "checkpoints",
    "command_inbox",
    "effects",
    "outbox",
):
    globals()[_name.upper()] = _owned_table(_name)


__all__ = ["LAYER2_SCHEMA", "Base"]
