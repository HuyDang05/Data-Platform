"""Organization-scoped SQLAlchemy metadata owned exclusively by L2-M08."""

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
        Column("next_attempt_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("safe_payload", LargeBinary, nullable=True),
        CheckConstraint("revision >= 0", name=f"{name}_revision_nonnegative"),
        CheckConstraint("fence >= 1", name=f"{name}_fence_positive"),
        UniqueConstraint("organization_id", "identity", name=f"uq_m08_{name}_tenant_identity"),
        Index(f"ix_m08_{name}_aggregate", "organization_id", "aggregate_id"),
        Index(f"ix_m08_{name}_state", "organization_id", "state"),
        Index(f"ix_m08_{name}_retry", "organization_id", "next_attempt_at"),
    ]
    return Table(f"m08_{name}", Base.metadata, *columns)


EVALUATION_SESSIONS = _owned_table("evaluation_sessions")
RULE_BUNDLES = _owned_table("rule_bundles")
RULE_RESULTS = _owned_table("rule_results")
QUALITY_REPORTS = _owned_table("quality_reports")
REVIEW_REQUIREMENTS = _owned_table("review_requirements")
REVIEW_TASKS = _owned_table("review_tasks")
REVIEW_LEASES = _owned_table("review_leases")
REVIEW_DECISIONS = _owned_table("review_decisions")
RULE_ADJUDICATIONS = _owned_table("rule_adjudications")
OUTCOME_EFFECTS = _owned_table("outcome_effects")
WAIT_SETS = _owned_table("wait_sets")
PUBLICATION_INTENTS = _owned_table("publication_intents")
MANIFESTS = _owned_table("manifests")
MANIFEST_HEADS = _owned_table("manifest_heads")
ARTIFACT_RECEIPTS = _owned_table("artifact_receipts")
LIFECYCLE_COMMANDS = _owned_table("lifecycle_commands")
RETENTION_PINS = _owned_table("retention_pins")
AUDIT_LOG = _owned_table("audit_log")
INBOX = _owned_table("inbox")
OUTBOX = _owned_table("outbox")


__all__ = ["LAYER2_SCHEMA", "Base"]
