"""SQLAlchemy metadata owned only by the `layer3_curated` schema."""

from sqlalchemy import (
    JSON as _JSON,
)
from sqlalchemy import (
    BigInteger as _BigInteger,
)
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKeyConstraint,
    Index,
    MetaData,
    Table,
    UniqueConstraint,
)
from sqlalchemy import (
    DateTime as _DateTime,
)
from sqlalchemy import (
    Integer as _Integer,
)
from sqlalchemy import (
    String as _String,
)
from sqlalchemy import (
    Text as _Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase

LAYER3_CURATED_SCHEMA = "layer3_curated"


class Base(DeclarativeBase):
    metadata = MetaData(
        schema=LAYER3_CURATED_SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        },
    )


JSON_DOCUMENT = _JSON().with_variant(JSONB, "postgresql")


def BigInteger(name: str, **kwargs: object) -> Column[object]:
    return Column(name, _BigInteger, **kwargs)  # type: ignore[arg-type]


def DateTime(name: str, *, timezone: bool = False, **kwargs: object) -> Column[object]:
    return Column(name, _DateTime(timezone=timezone), **kwargs)  # type: ignore[arg-type]


def Integer(name: str, **kwargs: object) -> Column[object]:
    return Column(name, _Integer, **kwargs)  # type: ignore[arg-type]


def JSON(name: str, **kwargs: object) -> Column[object]:
    return Column(name, JSON_DOCUMENT, **kwargs)  # type: ignore[arg-type]


def String(name: str, length: int, **kwargs: object) -> Column[object]:
    return Column(name, _String(length), **kwargs)  # type: ignore[arg-type]


def Text(name: str, **kwargs: object) -> Column[object]:
    return Column(name, _Text, **kwargs)  # type: ignore[arg-type]


ARTIFACT_VERSIONS = Table(
    "m01_artifact_versions",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("artifact_checksum", 64, nullable=False),
    String("group_kind", 32, nullable=False),
    String("producer_module", 16, nullable=False),
    String("contract_name", 128, nullable=False),
    String("contract_version", 32, nullable=False),
    Integer("expected_item_count", nullable=False),
    String("expected_root", 64, nullable=False),
    String("state", 32, nullable=False),
    Integer("verified_item_count"),
    String("verified_root", 64),
    DateTime("created_at", timezone=True, nullable=False),
    DateTime("verified_at", timezone=True),
    UniqueConstraint("organization_id", "artifact_id", "artifact_version"),
    CheckConstraint("artifact_version >= 1", name="artifact_version_positive"),
    CheckConstraint("expected_item_count >= 0", name="artifact_expected_count_nonnegative"),
)

PAGE_RECEIPTS = Table(
    "m01_page_receipts",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("manifest_id", 512, nullable=False),
    Integer("manifest_version", nullable=False),
    String("group_kind", 32, nullable=False),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("page_key", 512, nullable=False),
    Integer("page_number"),
    String("page_checksum", 64, nullable=False),
    Integer("item_count", nullable=False),
    String("item_root", 64, nullable=False),
    Integer("inserted_count", nullable=False),
    Integer("unchanged_count", nullable=False),
    String("validation_receipt_id", 256, nullable=False),
    String("validation_receipt_checksum", 64, nullable=False),
    String("idempotency_key_hash", 64, nullable=False),
    DateTime("committed_at", timezone=True, nullable=False),
    String("correlation_id", 512, nullable=False),
    UniqueConstraint(
        "organization_id",
        "manifest_id",
        "manifest_version",
        "group_kind",
        "artifact_id",
        "artifact_version",
        "page_key",
        name="uq_m01_page_identity",
    ),
    ForeignKeyConstraint(
        ["organization_id", "artifact_id", "artifact_version"],
        [
            "m01_artifact_versions.organization_id",
            "m01_artifact_versions.artifact_id",
            "m01_artifact_versions.artifact_version",
        ],
    ),
    CheckConstraint("item_count = inserted_count + unchanged_count", name="page_counts_reconcile"),
)

MANIFEST_BINDINGS = Table(
    "m01_manifest_bindings",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("scope_key", 512, nullable=False),
    String("manifest_id", 512, nullable=False),
    Integer("manifest_version", nullable=False),
    String("manifest_checksum", 64, nullable=False),
    String("lifecycle", 32, nullable=False),
    String("completeness", 16, nullable=False),
    String("route_reference", 512, nullable=False),
    DateTime("registered_at", timezone=True, nullable=False),
    String("correlation_id", 512, nullable=False),
    UniqueConstraint("organization_id", "manifest_id", "manifest_version"),
)

MEMBERSHIPS = Table(
    "m01_memberships",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("manifest_id", 512, nullable=False),
    Integer("manifest_version", nullable=False),
    String("object_kind", 32, nullable=False),
    String("object_identity", 512, nullable=False),
    Integer("object_version", nullable=False),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("state", 32, nullable=False),
    DateTime("valid_from", timezone=True),
    DateTime("tombstoned_at", timezone=True),
    UniqueConstraint(
        "organization_id",
        "manifest_id",
        "manifest_version",
        "object_kind",
        "object_identity",
        "object_version",
        name="uq_m01_membership_identity",
    ),
    Index("ix_m01_membership_object", "organization_id", "object_kind", "object_identity"),
    Index("ix_m01_membership_manifest_state", "organization_id", "manifest_id", "state"),
)

CURRENT_PROJECTIONS = Table(
    "m01_current_scope_projections",
    Base.metadata,
    String("organization_id", 64, primary_key=True),
    String("scope_key", 512, primary_key=True),
    String("manifest_id", 512, nullable=False),
    Integer("manifest_version", nullable=False),
    String("manifest_checksum", 64, nullable=False),
    String("receipt_id", 256, nullable=False),
    String("receipt_checksum", 64, nullable=False),
    BigInteger("projection_version", nullable=False),
    DateTime("activated_at", timezone=True, nullable=False),
    String("correlation_id", 512, nullable=False),
    CheckConstraint("projection_version >= 1", name="projection_version_positive"),
)

CURATED_OBJECTS = Table(
    "m01_curated_objects",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("object_kind", 32, nullable=False),
    String("object_identity", 512, nullable=False),
    Integer("object_version", nullable=False),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("artifact_checksum", 64, nullable=False),
    JSON("body", nullable=False),
    UniqueConstraint(
        "organization_id",
        "object_kind",
        "object_identity",
        "object_version",
        name="uq_m01_curated_object_identity",
    ),
)

VISIBILITY_COMMANDS = Table(
    "m01_visibility_commands",
    Base.metadata,
    String("command_id", 512, primary_key=True),
    String("command_checksum", 64, nullable=False),
    String("organization_id", 64, nullable=False),
    String("scope_key", 512, nullable=False),
    String("status", 32, nullable=False),
    BigInteger("projection_version", nullable=False),
    DateTime("applied_at", timezone=True, nullable=False),
)


def _identity_table(name: str, identity_column: str) -> Table:
    return Table(
        name,
        Base.metadata,
        String("organization_id", 64, primary_key=True),
        String(identity_column, 512, primary_key=True),
        String("kind", 64),
        String("source_asset_id", 512),
        DateTime("created_at", timezone=True, nullable=False),
    )


RECORD_IDENTITIES = _identity_table("m01_record_identities", "record_key")
DOCUMENT_IDENTITIES = _identity_table("m01_document_identities", "document_id")
ENTITY_IDENTITIES = _identity_table("m01_entity_identities", "entity_id")
FACT_IDENTITIES = _identity_table("m01_fact_identities", "fact_id")


def _version_table(name: str, identity_column: str) -> Table:
    return Table(
        name,
        Base.metadata,
        Integer("row_id", primary_key=True, autoincrement=True),
        String("organization_id", 64, nullable=False),
        String(identity_column, 512, nullable=False),
        Integer("version", nullable=False),
        String("artifact_id", 512, nullable=False),
        Integer("artifact_version", nullable=False),
        String("checksum", 64, nullable=False),
        JSON("body", nullable=False),
        UniqueConstraint("organization_id", identity_column, "version"),
        CheckConstraint("version >= 1", name=f"{name}_version_positive"),
    )


RECORD_VERSIONS = Table(
    "m01_record_versions",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("record_key", 512, nullable=False),
    Integer("version", nullable=False),
    String("collection", 256, nullable=False),
    String("business_key", 512),
    String("source_record_reference", 512),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    JSON("fields", nullable=False),
    String("checksum", 64, nullable=False),
    DateTime("created_at", timezone=True, nullable=False),
    UniqueConstraint("organization_id", "record_key", "version"),
    Index("ix_m01_record_business", "organization_id", "collection", "business_key"),
    Index("ix_m01_record_source", "organization_id", "source_record_reference"),
)

DOCUMENT_ELEMENTS = Table(
    "m01_document_element_versions",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("document_id", 512, nullable=False),
    String("element_id", 512, nullable=False),
    Integer("version", nullable=False),
    Integer("reading_order", nullable=False),
    String("parent_element_id", 512),
    String("role", 128, nullable=False),
    Text("text", nullable=False),
    String("text_checksum", 64, nullable=False),
    JSON("citation_locator", nullable=False),
    String("source_asset_id", 512),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("checksum", 64, nullable=False),
    # Explicit names: the ``uq_<table>_<column_0>`` convention gives both the same name, which
    # Postgres rejects (index names are unique per schema); SQLite never noticed.
    UniqueConstraint(
        "organization_id",
        "document_id",
        "version",
        "element_id",
        name="uq_m01_document_element_identity",
    ),
    UniqueConstraint(
        "organization_id",
        "document_id",
        "version",
        "reading_order",
        name="uq_m01_document_element_order",
    ),
    Index("ix_m01_document_asset", "organization_id", "source_asset_id"),
)

ENTITY_VERSIONS = Table(
    "m01_entity_versions",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("entity_id", 512, nullable=False),
    Integer("version", nullable=False),
    String("snapshot_id", 64, nullable=False),
    String("predecessor_snapshot_id", 64),
    JSON("attributes", nullable=False),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("checksum", 64, nullable=False),
    UniqueConstraint("organization_id", "entity_id", "version"),
    Index("ix_m01_entity_history", "organization_id", "entity_id", "version"),
)

ENTITY_MEMBERS = _version_table("m01_entity_member_versions", "member_id")
ENTITY_RELATIONS = Table(
    "m01_entity_relation_versions",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("relation_id", 512, nullable=False),
    Integer("version", nullable=False),
    String("subject_id", 512, nullable=False),
    String("predicate", 128, nullable=False),
    String("object_id", 512, nullable=False),
    Integer("confidence_bp", nullable=False),
    String("evidence_root", 64, nullable=False),
    String("artifact_id", 512, nullable=False),
    Integer("artifact_version", nullable=False),
    String("checksum", 64, nullable=False),
    UniqueConstraint("organization_id", "relation_id", "version"),
    Index("ix_m01_relation_subject", "organization_id", "subject_id", "predicate"),
    Index("ix_m01_relation_object", "organization_id", "object_id", "predicate"),
)

FACT_VERSIONS = _version_table("m01_semantic_fact_versions", "fact_id")
REFERENCE_BINDINGS = Table(
    "m01_reference_bindings",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("object_kind", 32, nullable=False),
    String("object_identity", 512, nullable=False),
    Integer("object_version", nullable=False),
    String("reference_kind", 16, nullable=False),
    String("reference_id", 512, nullable=False),
    String("reference_checksum", 64),
    String("validation_receipt_id", 256, nullable=False),
    String("validation_receipt_checksum", 64, nullable=False),
    DateTime("validated_at", timezone=True, nullable=False),
    UniqueConstraint(
        "organization_id",
        "object_kind",
        "object_identity",
        "object_version",
        "reference_kind",
        "reference_id",
        name="uq_m01_reference_binding",
    ),
    Index("ix_m01_reference_lookup", "organization_id", "reference_id"),
)

#: Identifying keys of a curated record (``domain.lookup_keys``), keyed by its M04 output
#: checksum. Which entity a key names is decided through ``MEMBER_OUTPUT_REFS``.
RECORD_LOOKUP_KEYS = Table(
    "m01_record_lookup_keys",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("output_checksum", 64, nullable=False),
    String("field_path", 128, nullable=False),
    String("key_kind", 16, nullable=False),
    String("key_value", 256, nullable=False),
    UniqueConstraint(
        "organization_id",
        "output_checksum",
        "field_path",
        "key_kind",
        "key_value",
        name="uq_m01_record_lookup_key",
    ),
    Index("ix_m01_lookup_key", "organization_id", "key_kind", "key_value"),
)

#: The M04 output (slice) behind each entity member: the join from a record to its entity.
MEMBER_OUTPUT_REFS = Table(
    "m01_member_output_refs",
    Base.metadata,
    Integer("row_id", primary_key=True, autoincrement=True),
    String("organization_id", 64, nullable=False),
    String("member_version_id", 512, nullable=False),
    String("entity_id", 512, nullable=False),
    String("entity_type", 32, nullable=False),
    String("output_checksum", 64, nullable=False),
    UniqueConstraint(
        "organization_id", "member_version_id", "entity_id", name="uq_m01_member_output_ref"
    ),
    Index("ix_m01_member_output", "organization_id", "output_checksum"),
)

AUDIT_EVENTS = Table(
    "m01_audit_events",
    Base.metadata,
    # BIGINT identity in PostgreSQL; INTEGER on the SQLite twin (its only autoincrement type).
    Column(
        "event_sequence",
        _BigInteger().with_variant(_Integer(), "sqlite"),
        primary_key=True,
        autoincrement=True,
    ),
    String("organization_id", 64, nullable=False),
    String("event_type", 64, nullable=False),
    String("correlation_id", 512, nullable=False),
    String("outcome_code", 128, nullable=False),
    JSON("safe_metadata", nullable=False),
    DateTime("occurred_at", timezone=True, nullable=False),
)

__all__ = ["LAYER3_CURATED_SCHEMA", "Base"]
