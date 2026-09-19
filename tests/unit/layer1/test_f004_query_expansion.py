"""Query derivation keeps exact identifiers, bounds expansion, and skips secrets."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    DataAsset,
    DeclaredTypeIdentity,
    ExternalIdentity,
    ObservationStatus,
    SchemaField,
)
from data_platform.layer1.domain.retrieval import (
    MAX_EXPANSION_TERMS,
    TermOrigin,
    build_retrieval_query,
)

NOW = datetime(2026, 9, 19, 8, tzinfo=UTC)
TENANT = "synthetic-tenant"
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _field(name: str, ordinal: int) -> SchemaField:
    return SchemaField(
        name=name,
        ordinal_position=ordinal,
        source_datatype="text",
        declared_type_identity=DeclaredTypeIdentity("pg_catalog", "text"),
        canonical_datatype=CanonicalDataType.STRING,
        nullable=True,
    )


def _table_asset(fields: tuple[SchemaField, ...]) -> tuple[DataAsset, CanonicalMetadata]:
    identity = ExternalIdentity("ERP_DB", "public", "tbl_24")
    metadata = CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=identity,
        object_comment="Payroll",
        fields=fields,
        relationships=(),
    )
    asset = DataAsset(
        id=uuid4(),
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint="a" * 64,
        display_name="tbl_24",
        asset_type=AssetType.TABLE,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=uuid4(),
        current_version_number=1,
        current_fingerprint="b" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=uuid4(),
        row_version=1,
    )
    return asset, metadata


def test_expansion_keeps_exact_identifiers_and_stays_within_20_terms() -> None:
    fields = tuple(_field(f"col_{index}", index + 1) for index in range(40))
    fields = (_field("ma_nv", 1), _field("password", 2), *fields)
    asset, metadata = _table_asset(fields)
    query = build_retrieval_query(
        target_asset=asset,
        target_asset_version=1,
        metadata=metadata,
        user_query="ma_nv",
        snapshot_ids=(uuid4(),),
    )
    terms = [item.term for item in query.expanded_terms]
    assert query.original_terms == ("ma_nv",)
    assert "ma_nv" in terms
    assert "ERP_DB.public.tbl_24" in query.derived_terms
    assert len(query.expanded_terms) <= MAX_EXPANSION_TERMS
    assert all(item.origin in TermOrigin for item in query.expanded_terms)
    assert "password" not in terms
    assert all(item.origin is not None for item in query.expanded_terms)


def test_unmasked_checksums_are_not_derived() -> None:
    asset, metadata = _table_asset((_field("ma_nv", 1),))
    query = build_retrieval_query(
        target_asset=asset,
        target_asset_version=1,
        metadata=metadata,
        user_query="lookup",
        snapshot_ids=(),
    )
    terms = [item.term.casefold() for item in query.expanded_terms]
    assert not any("checksum" in term for term in terms)
    assert "a" * 64 not in terms
