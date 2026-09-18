"""Golden F001/F002 identities remain stable after F003 extensions."""

from __future__ import annotations

from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    AssetType,
    ExternalIdentity,
    FileExternalIdentity,
    TechnicalAssetObservation,
    canonicalize_observations,
    external_identity_fingerprint,
    stable_asset_id,
)
from data_platform.layer1.domain.source import (
    file_collection_endpoint_fingerprint,
    logical_endpoint_fingerprint,
)

SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


@pytest.mark.unit
def test_f001_identity_and_fingerprint_golden_values_remain_unchanged() -> None:
    identity = ExternalIdentity("crm_dev", "public", "orders")
    observation = TechnicalAssetObservation(identity, AssetType.TABLE, None, (), ())

    assert logical_endpoint_fingerprint("crm-db", 5432, "crm_dev") == (
        "0bb880003ce4073189e9c6622b8aa54384c1eab9fa0f3e1bd011ce575e52d1eb"
    )
    assert stable_asset_id("synthetic-tenant", SOURCE_ID, identity) == UUID(
        "2d72cb81-36b8-587d-aa36-d501ede7a2c5"
    )
    assert canonicalize_observations("synthetic-tenant", SOURCE_ID, (observation,))[
        0
    ].fingerprint == ("8bd5b33ebb1b847d2420811851b6681be6148f098ae6d3a21bb1142223ed02bd")


@pytest.mark.unit
def test_f002_file_identity_and_location_fingerprints_remain_unchanged() -> None:
    identity = FileExternalIdentity("public/Guide.pdf")

    assert external_identity_fingerprint(identity) == (
        "842fde98468044cfb2cb9d63221f1ebd133497a0ff6ffdeb395ae0247dc7b964"
    )
    assert (
        file_collection_endpoint_fingerprint("https://storage.example.test", "docs", "manuals/")
        == "eaee1f08986a8959d1eebc3d7feeb2be5bdc64bbc16761832630ec9bffd4b797"
    )
