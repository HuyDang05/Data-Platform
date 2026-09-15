"""Golden F001 identities and metadata semantics protected while F002 expands Layer 1."""

from __future__ import annotations

from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    AssetType,
    ExternalIdentity,
    TechnicalAssetObservation,
    canonicalize_observations,
    diff_canonical_metadata,
    stable_asset_id,
)
from data_platform.layer1.domain.source import logical_endpoint_fingerprint

SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


@pytest.mark.unit
def test_f001_postgresql_identity_and_endpoint_golden_values_are_unchanged() -> None:
    identity = ExternalIdentity("crm_dev", "public", "orders")

    assert logical_endpoint_fingerprint("crm-db", 5432, "crm_dev") == (
        "0bb880003ce4073189e9c6622b8aa54384c1eab9fa0f3e1bd011ce575e52d1eb"
    )
    assert stable_asset_id("synthetic-tenant", SOURCE_ID, identity) == UUID(
        "2d72cb81-36b8-587d-aa36-d501ede7a2c5"
    )


@pytest.mark.unit
def test_f001_postgresql_fingerprint_and_diff_golden_values_are_unchanged() -> None:
    observation = TechnicalAssetObservation(
        identity=ExternalIdentity("crm_dev", "public", "orders"),
        asset_type=AssetType.TABLE,
        object_comment=None,
        fields=(),
        relationships=(),
    )

    candidate = canonicalize_observations("synthetic-tenant", SOURCE_ID, (observation,))[0]

    assert candidate.external_identity_fingerprint == (
        "88a69a651c824b511b0be0ad72eaef601d944663ba7c4fea2b98719b9b068e3c"
    )
    assert candidate.fingerprint == (
        "8bd5b33ebb1b847d2420811851b6681be6148f098ae6d3a21bb1142223ed02bd"
    )
    assert diff_canonical_metadata(candidate.metadata, candidate.metadata) == ()
