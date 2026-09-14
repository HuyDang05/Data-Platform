"""US7 stable identity and semantic fingerprint properties."""

from __future__ import annotations

from dataclasses import fields, replace
from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    AssetType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    TechnicalRelationshipObservation,
    canonicalize_observations,
)

SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
IDENTITY = ExternalIdentity("crm_dev", "public", "orders")


def _observation() -> TechnicalAssetObservation:
    return TechnicalAssetObservation(
        identity=IDENTITY,
        asset_type=AssetType.TABLE,
        object_comment="first comment",
        fields=(
            TechnicalFieldObservation(
                name="id",
                ordinal_position=1,
                source_datatype="bigint",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
                nullable=False,
                default_expression="nextval('orders_id_seq')",
                comment="identifier",
                primary_key_ordinal=1,
            ),
            TechnicalFieldObservation(
                name="customer_id",
                ordinal_position=2,
                source_datatype="bigint",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
                nullable=False,
                comment="customer reference",
            ),
        ),
        relationships=(
            TechnicalRelationshipObservation(
                source_columns=("customer_id",),
                target=ExternalIdentity("crm_dev", "public", "customer"),
                target_columns=("id",),
            ),
            TechnicalRelationshipObservation(
                source_columns=("id",),
                target=ExternalIdentity("crm_dev", "archive", "orders"),
                target_columns=("id",),
            ),
        ),
    )


@pytest.mark.unit
def test_fingerprint_ignores_raw_order_comments_defaults_timestamps_and_oids() -> None:
    original = _observation()
    noisy_fields = tuple(
        replace(field, comment="changed", default_expression="different()")
        for field in reversed(original.fields)
    )
    reordered = replace(
        original,
        object_comment="changed object comment",
        fields=noisy_fields,
        relationships=tuple(reversed(original.relationships)),
    )

    first = canonicalize_observations("synthetic-tenant", SOURCE_ID, (original,))[0]
    second = canonicalize_observations("synthetic-tenant", SOURCE_ID, (reordered,))[0]

    assert first.asset_id == second.asset_id
    assert first.fingerprint == second.fingerprint
    assert [field.name for field in second.metadata.fields] == ["id", "customer_id"]
    assert [item.source_columns for item in first.metadata.relationships] == [
        item.source_columns for item in second.metadata.relationships
    ]
    observation_fields = {item.name for item in fields(TechnicalAssetObservation)}
    assert observation_fields.isdisjoint({"oid", "observed_at", "timestamp"})


def _change_asset_type(value: TechnicalAssetObservation) -> TechnicalAssetObservation:
    return replace(value, asset_type=AssetType.VIEW)


def _change_field_name(value: TechnicalAssetObservation) -> TechnicalAssetObservation:
    return replace(value, fields=(replace(value.fields[0], name="order_id"), *value.fields[1:]))


def _change_source_type(value: TechnicalAssetObservation) -> TechnicalAssetObservation:
    return replace(
        value,
        fields=(replace(value.fields[0], source_datatype="numeric"), *value.fields[1:]),
    )


def _change_nullability(value: TechnicalAssetObservation) -> TechnicalAssetObservation:
    return replace(value, fields=(replace(value.fields[0], nullable=True), *value.fields[1:]))


def _change_primary_key(value: TechnicalAssetObservation) -> TechnicalAssetObservation:
    return replace(
        value,
        fields=(replace(value.fields[0], primary_key_ordinal=None), *value.fields[1:]),
    )


def _change_foreign_key(value: TechnicalAssetObservation) -> TechnicalAssetObservation:
    changed = replace(
        value.relationships[0],
        target=ExternalIdentity("crm_dev", "public", "account"),
    )
    return replace(value, relationships=(changed, *value.relationships[1:]))


@pytest.mark.unit
@pytest.mark.parametrize(
    "mutation",
    (
        _change_asset_type,
        _change_field_name,
        _change_source_type,
        _change_nullability,
        _change_primary_key,
        _change_foreign_key,
    ),
)
def test_fingerprint_changes_for_core_schema_semantics(mutation: object) -> None:
    original = _observation()
    changed = mutation(original)  # type: ignore[operator]

    baseline = canonicalize_observations("synthetic-tenant", SOURCE_ID, (original,))[0]
    candidate = canonicalize_observations("synthetic-tenant", SOURCE_ID, (changed,))[0]

    assert candidate.asset_id == baseline.asset_id
    assert candidate.fingerprint != baseline.fingerprint


@pytest.mark.unit
def test_asset_collection_order_does_not_change_identity_or_fingerprint() -> None:
    orders = _observation()
    customer = replace(
        orders,
        identity=ExternalIdentity("crm_dev", "public", "customer"),
        relationships=(),
    )

    forward = canonicalize_observations("synthetic-tenant", SOURCE_ID, (orders, customer))
    reverse = canonicalize_observations("synthetic-tenant", SOURCE_ID, (customer, orders))

    assert [(item.asset_id, item.fingerprint) for item in forward] == [
        (item.asset_id, item.fingerprint) for item in reverse
    ]
