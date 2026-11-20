"""SQLAlchemy metadata owned only by the ``layer3_vector`` schema (L3-M02).

``embedding`` is ``vector(1024)`` on PostgreSQL/pgvector (exact cosine oracle; HNSW is a derived,
capability-gated index). Other dialects (local unit tests) store the same float32 values as JSON;
they cannot prove pgvector behavior and are never CP04 evidence.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator, UserDefinedType

LAYER3_VECTOR_SCHEMA = "layer3_vector"
VERSION_TABLE = "alembic_version_l3_m02"
DENSE_DIMENSION = 1024

metadata = MetaData(
    schema=LAYER3_VECTOR_SCHEMA,
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    },
)
JSON_DOCUMENT = JSON().with_variant(JSONB, "postgresql")


class _PgVector(UserDefinedType[Any]):
    cache_ok = True

    def __init__(self, dimension: int) -> None:
        self.dimension = dimension

    def get_col_spec(self, **_: object) -> str:
        return f"vector({self.dimension})"


def vector_literal(values: tuple[float, ...] | list[float]) -> str:
    """pgvector text literal; ``repr`` keeps the exact float32-representable doubles."""
    return "[" + ",".join(repr(float(value)) for value in values) + "]"


def parse_vector(value: str) -> tuple[float, ...]:
    text = value.strip()
    if text.startswith("["):
        return tuple(float(item) for item in text[1:-1].split(",") if item)
    return tuple(float(item) for item in json.loads(text))


class Vector1024(TypeDecorator[tuple[float, ...]]):
    """``vector(1024)`` on PostgreSQL; JSON text elsewhere."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(_PgVector(DENSE_DIMENSION))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        values = tuple(float(item) for item in value)
        if len(values) != DENSE_DIMENSION:
            raise ValueError("vector(1024) requires exactly 1024 values")
        return vector_literal(values) if dialect.name == "postgresql" else json.dumps(values)

    def process_result_value(self, value: Any, dialect: Dialect) -> tuple[float, ...] | None:
        if value is None:
            return None
        if isinstance(value, (list, tuple)):
            return tuple(float(item) for item in value)
        return parse_vector(str(value))


def _org() -> Column[str]:
    return Column("organization_id", String(64), nullable=False)


ARTIFACT_VERSIONS = Table(
    "m02_artifact_versions",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("artifact_checksum", String(64), nullable=False),
    Column("group_kind", String(32), nullable=False),
    Column("producer_module", String(16), nullable=False),
    Column("collection_root", String(64), nullable=False),
    Column("profile_root", String(64)),
    Column("expected_item_count", Integer, nullable=False),
    Column("state", String(32), nullable=False),
    Column("verified_item_count", Integer),
    Column("verified_root", String(64)),
    Column("failure_code", String(64)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("verified_at", DateTime(timezone=True)),
    UniqueConstraint("organization_id", "artifact_id", "artifact_version", name="uq_m02_artifact"),
    CheckConstraint("artifact_version >= 1", name="artifact_version_positive"),
    CheckConstraint("expected_item_count >= 1", name="artifact_count_positive"),
    CheckConstraint("group_kind IN ('CHUNK_SETS','EMBEDDING_SETS')", name="artifact_group"),
    CheckConstraint("producer_module = 'L2-M07'", name="artifact_producer"),
    CheckConstraint(
        "state IN ('MATERIALIZING','VERIFIED','FAILED_INTEGRITY')", name="artifact_state"
    ),
)

ARTIFACT_ITEMS = Table(
    "m02_artifact_items",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("item_kind", String(16), nullable=False),
    Column("item_id", String(1024), nullable=False),
    Column("item_version", Integer, nullable=False),
    Column("ordinal", Integer, nullable=False),
    Column("owner_checksum", String(64), nullable=False),
    UniqueConstraint(
        "organization_id",
        "artifact_id",
        "artifact_version",
        "item_kind",
        "item_id",
        "item_version",
        name="uq_m02_artifact_item",
    ),
)

PAGE_RECEIPTS = Table(
    "m02_page_receipts",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("manifest_id", String(512), nullable=False),
    Column("manifest_version", Integer, nullable=False),
    Column("group_kind", String(32), nullable=False),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("page_key", String(512), nullable=False),
    Column("page_number", Integer, nullable=False),
    Column("owner_page_checksum", String(64), nullable=False),
    Column("item_count", Integer, nullable=False),
    Column("item_root", String(64), nullable=False),
    Column("inserted_count", Integer, nullable=False),
    Column("unchanged_count", Integer, nullable=False),
    Column("reference_receipt_id", String(1024), nullable=False),
    Column("reference_receipt_checksum", String(64), nullable=False),
    Column("idempotency_key_hash", String(64), nullable=False),
    Column("committed_at", DateTime(timezone=True), nullable=False),
    Column("correlation_id", String(512), nullable=False),
    UniqueConstraint(
        "organization_id",
        "manifest_id",
        "manifest_version",
        "group_kind",
        "artifact_id",
        "artifact_version",
        "page_key",
        name="uq_m02_page_identity",
    ),
    UniqueConstraint("organization_id", "idempotency_key_hash", name="uq_m02_page_idempotency"),
    CheckConstraint("item_count = inserted_count + unchanged_count", name="page_counts"),
    CheckConstraint("item_count BETWEEN 1 AND 500", name="page_bounded"),
)

MANIFEST_BINDINGS = Table(
    "m02_manifest_bindings",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("scope_key", String(512), nullable=False),
    Column("manifest_id", String(512), nullable=False),
    Column("manifest_version", Integer, nullable=False),
    Column("manifest_checksum", String(64), nullable=False),
    Column("registered_at", DateTime(timezone=True), nullable=False),
    Column("correlation_id", String(512), nullable=False),
    UniqueConstraint("organization_id", "manifest_id", "manifest_version", name="uq_m02_manifest"),
)

MANIFEST_ARTIFACTS = Table(
    "m02_manifest_artifacts",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("manifest_id", String(512), nullable=False),
    Column("manifest_version", Integer, nullable=False),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    UniqueConstraint(
        "organization_id",
        "manifest_id",
        "manifest_version",
        "artifact_id",
        "artifact_version",
        name="uq_m02_manifest_artifact",
    ),
)

CHUNK_VERSIONS = Table(
    "m02_chunk_versions",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("chunk_id", String(1024), nullable=False),
    Column("chunk_version", Integer, nullable=False),
    Column("chunk_checksum", String(64), nullable=False),
    Column("chunk_set_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("artifact_checksum", String(64), nullable=False),
    Column("ordinal", Integer, nullable=False),
    Column("asset_id", String(1024)),
    Column("document_id", String(1024)),
    Column("document_type", String(1024)),
    Column("classification", String(16), nullable=False),
    Column("text_masked", Text, nullable=False),
    Column("text_checksum", String(64), nullable=False),
    Column("citation_map_id", String(1024), nullable=False),
    Column("citation_map_version", Integer, nullable=False),
    Column("citation_checksum", String(64), nullable=False),
    Column("citation_map", JSON_DOCUMENT, nullable=False),
    Column("evidence_reference_ids", JSON_DOCUMENT, nullable=False),
    Column("source_reference_ids", JSON_DOCUMENT, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("organization_id", "chunk_id", "chunk_version", name="uq_m02_chunk_version"),
    CheckConstraint(
        "classification IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')",
        name="chunk_classification",
    ),
    Index("ix_m02_chunk_asset", "organization_id", "asset_id", "document_id"),
    Index("ix_m02_chunk_type", "organization_id", "classification", "document_type"),
    Index("ix_m02_chunk_set", "organization_id", "chunk_set_id", "ordinal"),
)

EMBEDDING_PROFILES = Table(
    "m02_embedding_profiles",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("profile_root", String(64), nullable=False),
    Column("profile_id", String(1024), nullable=False),
    Column("kind", String(16), nullable=False),
    Column("dimension", Integer, nullable=False),
    Column("model_id", String(1024)),
    Column("model_revision", String(1024)),
    Column("execution_kind", String(64)),
    Column("tokenizer_root", String(64)),
    Column("preprocessing_root", String(64)),
    Column("masking_root", String(64)),
    Column("analyzer_root", String(64)),
    Column("vocabulary_root", String(64)),
    Column("corpus_constants_root", String(64)),
    Column("k1", Float),
    Column("b", Float),
    Column("document_count", Integer),
    Column("average_length", Float),
    Column("profile_checksum", String(64), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("organization_id", "profile_root", name="uq_m02_profile"),
    CheckConstraint("kind IN ('DENSE','LEXICAL')", name="profile_kind"),
    CheckConstraint("kind <> 'DENSE' OR dimension = 1024", name="dense_profile_1024"),
)

VOCABULARY_TERMS = Table(
    "m02_vocabulary_terms",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("profile_root", String(64), nullable=False),
    Column("vocabulary_root", String(64), nullable=False),
    Column("term_id", Integer, nullable=False),
    Column("token", String(512), nullable=False),
    Column("document_frequency", Integer, nullable=False),
    Column("term_checksum", String(64), nullable=False),
    UniqueConstraint("organization_id", "profile_root", "term_id", name="uq_m02_vocabulary_term"),
    CheckConstraint("term_id >= 0", name="term_id_nonnegative"),
)

DENSE_VECTORS = Table(
    "m02_dense_vectors",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("profile_root", String(64), nullable=False),
    Column("chunk_id", String(1024), nullable=False),
    Column("chunk_version", Integer, nullable=False),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("row_checksum", String(64), nullable=False),
    Column("vector_checksum", String(64), nullable=False),
    Column("embedding", Vector1024(), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "organization_id", "profile_root", "chunk_id", "chunk_version", name="uq_m02_dense_vector"
    ),
    Index("ix_m02_dense_profile_chunk", "organization_id", "profile_root", "chunk_id"),
)

LEXICAL_VECTORS = Table(
    "m02_lexical_vectors",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("profile_root", String(64), nullable=False),
    Column("vocabulary_root", String(64), nullable=False),
    Column("chunk_id", String(1024), nullable=False),
    Column("chunk_version", Integer, nullable=False),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("vector_checksum", String(64), nullable=False),
    Column("nonzero_count", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "organization_id",
        "profile_root",
        "chunk_id",
        "chunk_version",
        name="uq_m02_lexical_vector",
    ),
)

LEXICAL_TERM_WEIGHTS = Table(
    "m02_lexical_term_weights",
    metadata,
    Column("row_id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True),
    _org(),
    Column("profile_root", String(64), nullable=False),
    Column("chunk_id", String(1024), nullable=False),
    Column("chunk_version", Integer, nullable=False),
    Column("term_id", Integer, nullable=False),
    Column("weight", Float, nullable=False),
    Column("pair_ordinal", Integer, nullable=False),
    UniqueConstraint(
        "organization_id",
        "profile_root",
        "chunk_id",
        "chunk_version",
        "term_id",
        name="uq_m02_lexical_term",
    ),
    CheckConstraint("weight > 0", name="weight_positive"),
    Index("ix_m02_lexical_term_lookup", "organization_id", "profile_root", "term_id"),
)

MEMBERSHIPS = Table(
    "m02_memberships",
    metadata,
    Column("row_id", Integer, primary_key=True, autoincrement=True),
    _org(),
    Column("manifest_id", String(512), nullable=False),
    Column("manifest_version", Integer, nullable=False),
    Column("item_kind", String(16), nullable=False),
    Column("item_id", String(1024), nullable=False),
    Column("item_version", Integer, nullable=False),
    Column("artifact_id", String(1024), nullable=False),
    Column("artifact_version", Integer, nullable=False),
    Column("state", String(16), nullable=False),
    Column("valid_from", DateTime(timezone=True)),
    Column("tombstoned_at", DateTime(timezone=True)),
    UniqueConstraint(
        "organization_id",
        "manifest_id",
        "manifest_version",
        "item_kind",
        "item_id",
        "item_version",
        name="uq_m02_membership",
    ),
    CheckConstraint(
        "state IN ('MATERIALIZED','CURRENT','HISTORICAL','REVOKED')", name="membership_state"
    ),
    Index("ix_m02_membership_item", "organization_id", "item_kind", "item_id", "item_version"),
    Index("ix_m02_membership_manifest", "organization_id", "manifest_id", "state"),
)

CURRENT_PROJECTIONS = Table(
    "m02_current_scope_projections",
    metadata,
    Column("organization_id", String(64), primary_key=True),
    Column("scope_key", String(512), primary_key=True),
    Column("manifest_id", String(512), nullable=False),
    Column("manifest_version", Integer, nullable=False),
    Column("manifest_checksum", String(64), nullable=False),
    Column("receipt_id", String(512), nullable=False),
    Column("receipt_checksum", String(64), nullable=False),
    Column("projection_version", BigInteger, nullable=False),
    Column("activated_at", DateTime(timezone=True), nullable=False),
    Column("revoked_at", DateTime(timezone=True)),
    Column("correlation_id", String(512), nullable=False),
    CheckConstraint("projection_version >= 1", name="projection_version_positive"),
)

VISIBILITY_COMMANDS = Table(
    "m02_visibility_commands",
    metadata,
    Column("command_id", String(512), primary_key=True),
    Column("command_checksum", String(64), nullable=False),
    _org(),
    Column("scope_key", String(512), nullable=False),
    Column("status", String(16), nullable=False),
    Column("projection_version", BigInteger, nullable=False),
    Column("applied_at", DateTime(timezone=True), nullable=False),
)

AUDIT_EVENTS = Table(
    "m02_audit_events",
    metadata,
    Column("event_sequence", BigInteger().with_variant(Integer, "sqlite"), primary_key=True),
    _org(),
    Column("event_type", String(64), nullable=False),
    Column("correlation_id", String(512), nullable=False),
    Column("outcome_code", String(128), nullable=False),
    Column("safe_metadata", JSON_DOCUMENT, nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
)

CORE_TABLES = (
    ARTIFACT_VERSIONS,
    ARTIFACT_ITEMS,
    PAGE_RECEIPTS,
    MANIFEST_BINDINGS,
    MANIFEST_ARTIFACTS,
    MEMBERSHIPS,
    CURRENT_PROJECTIONS,
    VISIBILITY_COMMANDS,
    AUDIT_EVENTS,
)
CONTENT_TABLES = (
    CHUNK_VERSIONS,
    EMBEDDING_PROFILES,
    VOCABULARY_TERMS,
    DENSE_VECTORS,
    LEXICAL_VECTORS,
    LEXICAL_TERM_WEIGHTS,
)

__all__ = [
    "ARTIFACT_ITEMS",
    "ARTIFACT_VERSIONS",
    "AUDIT_EVENTS",
    "CHUNK_VERSIONS",
    "CONTENT_TABLES",
    "CORE_TABLES",
    "CURRENT_PROJECTIONS",
    "DENSE_DIMENSION",
    "DENSE_VECTORS",
    "EMBEDDING_PROFILES",
    "LAYER3_VECTOR_SCHEMA",
    "LEXICAL_TERM_WEIGHTS",
    "LEXICAL_VECTORS",
    "MANIFEST_ARTIFACTS",
    "MANIFEST_BINDINGS",
    "MEMBERSHIPS",
    "PAGE_RECEIPTS",
    "VERSION_TABLE",
    "VISIBILITY_COMMANDS",
    "VOCABULARY_TERMS",
    "Vector1024",
    "metadata",
    "parse_vector",
    "vector_literal",
]
