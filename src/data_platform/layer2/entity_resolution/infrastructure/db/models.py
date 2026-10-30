from sqlalchemy import BigInteger, Column, DateTime, LargeBinary, MetaData, String, Table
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


def _safe_table(name: str, *, payload: bool = False) -> Table:
    columns: list[SchemaItem] = [
        Column("organization_id", String(64), primary_key=True),
        Column("identity", String(128), primary_key=True),
        Column("session_id", String(64), nullable=True, index=True),
        Column("state", String(32), nullable=False),
        Column("checksum", String(64), nullable=False),
        Column("revision", BigInteger, nullable=False, default=0),
        Column("created_at", DateTime(timezone=True), nullable=False),
    ]
    if payload:
        columns.append(Column("safe_payload", LargeBinary, nullable=True))
    return Table(name, Base.metadata, *columns)


for _name in (
    "command_inbox",
    "sessions",
    "work_manifests",
    "members",
    "candidates",
    "features",
    "conflicts",
    "decisions",
    "entity_heads",
    "snapshots",
    "memberships",
    "relations",
    "transitions",
    "evaluations",
    "checkpoints",
    "batches",
    "status_outbox",
    "review_outbox",
    "effects",
    "batch_pages",
):
    globals()[_name.upper()] = _safe_table(f"m05_{_name}", payload=True)
