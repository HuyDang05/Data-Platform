"""F003/US1 REST identity canonicalization and JCS fingerprint stability."""

from __future__ import annotations

from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    canonicalize_capability_metadata,
)

SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


@pytest.mark.unit
def test_jcs_fingerprint_is_stable_for_equivalent_capability_metadata() -> None:
    metadata = CanonicalCapabilityMetadata(
        asset_type=AssetType.API_OPERATION,
        identity=ApiOperationIdentity("GET", "/customers/{}"),
        display_name="GET /customers/{id}",
        metadata={"tags": ["customers"], "deprecated": False},
        provenance={"json_pointer": "/paths/~1customers~1{id}/get"},
    )
    first = canonicalize_capability_metadata("synthetic-tenant", SOURCE_ID, metadata)
    second = canonicalize_capability_metadata("synthetic-tenant", SOURCE_ID, metadata)
    assert first.fingerprint == second.fingerprint
    assert first.fingerprint_algorithm == "sha256-jcs-f003-v1"
