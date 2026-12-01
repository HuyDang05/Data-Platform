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
    "policy_registry",
    "policy_assignments",
    "candidate_pair_heads",
    "segment_promotions",
    "member_profiles",
    "member_logical_heads",
    "member_successors",
    "member_entity_heads",
    "review_requirements",
    "gold_fixtures",
    # l2w5_0001: durable operator review decisions and scope declarations.
    "review_decisions",
    "scope_declarations",
):
    globals()[_name.upper()] = _safe_table(f"m05_{_name}", payload=True)


BLOCK_ENTRIES = Table(
    "m05_block_entries",
    Base.metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("block_digest", String(64), primary_key=True),
    Column("member_version_id", String(64), primary_key=True),
    Column("block_code", String(128), nullable=False),
    Column("block_version", String(64), nullable=False),
    Column("evidence_root", String(64), nullable=False),
    Column("state", String(32), nullable=False, default="ACTIVE"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index(
        "ix_m05_block_member_active",
        "organization_id",
        "member_version_id",
        "state",
    ),
    Index(
        "ix_m05_block_lookup_active",
        "organization_id",
        "block_digest",
        "state",
    ),
)
