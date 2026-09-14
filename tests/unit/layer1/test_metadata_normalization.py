"""US5 observation-to-canonical normalization tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalDataType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    ResolutionStatus,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    TechnicalRelationshipObservation,
    canonicalize_observations,
)

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _field(
    name: str,
    ordinal: int,
    source_type: str,
    declared_type: str,
    category: str,
    *,
    primary_key_ordinal: int | None = None,
) -> TechnicalFieldObservation:
    return TechnicalFieldObservation(
        name=name,
        ordinal_position=ordinal,
        source_datatype=source_type,
        declared_type_identity=DeclaredTypeIdentity("pg_catalog", declared_type, category),
        nullable=False,
        primary_key_ordinal=primary_key_ordinal,
    )


@pytest.mark.unit
def test_normalization_preserves_identifiers_types_and_composite_order() -> None:
    orders = ExternalIdentity("CRM.Main", "Sales", "Order Header")
    lines = ExternalIdentity("CRM.Main", "Sales", "Order.Line")
    observations = (
        TechnicalAssetObservation(
            identity=lines,
            asset_type=AssetType.TABLE,
            object_comment="Synthetic lines",
            fields=(
                _field("Tenant", 2, "text", "text", "S", primary_key_ordinal=2),
                _field("OrderID", 1, "bigint", "int8", "N", primary_key_ordinal=1),
                _field("Payload", 3, "jsonb", "jsonb", "U"),
            ),
            relationships=(
                TechnicalRelationshipObservation(
                    source_columns=("OrderID", "Tenant"),
                    target=orders,
                    target_columns=("ID", "Tenant"),
                ),
            ),
        ),
        TechnicalAssetObservation(
            identity=orders,
            asset_type=AssetType.TABLE,
            object_comment=None,
            fields=(_field("ID", 1, "bigint", "int8", "N"),),
            relationships=(),
        ),
    )

    candidates = canonicalize_observations("synthetic-tenant", SOURCE_ID, observations)
    line = next(item for item in candidates if item.metadata.identity == lines)

    assert line.metadata.identity.canonical == ("CRM.Main", "Sales", "Order.Line")
    assert [field.name for field in line.metadata.fields] == ["OrderID", "Tenant", "Payload"]
    assert [field.primary_key_ordinal for field in line.metadata.fields] == [1, 2, None]
    assert [field.canonical_datatype for field in line.metadata.fields] == [
        CanonicalDataType.INTEGER,
        CanonicalDataType.STRING,
        CanonicalDataType.JSON,
    ]
    relationship = line.metadata.relationships[0]
    assert relationship.source_columns == ("OrderID", "Tenant")
    assert relationship.target_columns == ("ID", "Tenant")
    assert relationship.resolution_status is ResolutionStatus.RESOLVED
    assert relationship.target_asset_id == candidates[0].asset_id


@pytest.mark.unit
def test_external_fk_and_datatype_families_are_canonical() -> None:
    identity = ExternalIdentity("crm_dev", "public", "typed_object")
    external = ExternalIdentity("crm_dev", "private", "owner")
    types = (
        ("enabled", "boolean", "bool", "B", CanonicalDataType.BOOLEAN),
        ("amount", "numeric(12,2)", "numeric", "N", CanonicalDataType.NUMBER),
        ("day", "date", "date", "D", CanonicalDataType.DATE),
        ("at", "timestamp with time zone", "timestamptz", "D", CanonicalDataType.DATETIME),
        ("identifier", "uuid", "uuid", "U", CanonicalDataType.UUID),
        ("tags", "text[]", "_text", "A", CanonicalDataType.ARRAY),
        ("status", "order_status", "order_status", "E", CanonicalDataType.ENUM),
    )
    observation = TechnicalAssetObservation(
        identity=identity,
        asset_type=AssetType.VIEW,
        object_comment=None,
        fields=tuple(
            _field(name, ordinal, source, declared, category)
            for ordinal, (name, source, declared, category, _expected) in enumerate(types, 1)
        ),
        relationships=(TechnicalRelationshipObservation(("identifier",), external, ("id",)),),
    )

    candidate = canonicalize_observations("synthetic-tenant", SOURCE_ID, (observation,))[0]

    assert [field.canonical_datatype for field in candidate.metadata.fields] == [
        item[4] for item in types
    ]
    assert candidate.metadata.relationships[0].resolution_status is ResolutionStatus.EXTERNAL
    assert candidate.metadata.relationships[0].target_asset_id is None


@pytest.mark.unit
def test_canonical_fingerprint_is_independent_of_observation_order_and_comments() -> None:
    identity = ExternalIdentity("crm_dev", "public", "customer")
    fields = (
        _field("id", 1, "bigint", "int8", "N"),
        _field("name", 2, "text", "text", "S"),
    )
    first = TechnicalAssetObservation(identity, AssetType.TABLE, "first", fields, ())
    second = TechnicalAssetObservation(identity, AssetType.TABLE, "changed", fields[::-1], ())

    a = canonicalize_observations("synthetic-tenant", SOURCE_ID, (first,))[0]
    b = canonicalize_observations("synthetic-tenant", SOURCE_ID, (second,))[0]

    assert a.asset_id == b.asset_id
    assert a.fingerprint == b.fingerprint
    assert a.metadata.object_comment != b.metadata.object_comment


@pytest.mark.unit
def test_duplicate_asset_or_field_observation_is_rejected() -> None:
    identity = ExternalIdentity("crm_dev", "public", "customer")
    observation = TechnicalAssetObservation(
        identity,
        AssetType.TABLE,
        None,
        (_field("id", 1, "bigint", "int8", "N"),),
        (),
    )
    with pytest.raises(ValueError):
        canonicalize_observations("synthetic-tenant", SOURCE_ID, (observation, observation))
