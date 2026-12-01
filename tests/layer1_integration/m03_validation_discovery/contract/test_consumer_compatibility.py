"""Compatibility checks at the M01/M02/Layer 2 contract boundaries."""

from __future__ import annotations

from typing import get_args

import pytest

from data_platform.layer1_integration.m02_connector_adapters.contracts.v1 import (
    TechnicalDiscoveryPageV1,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    ConnectorReadReferenceV1,
    M03EventEnvelopeV1,
    M03PublicationFactV1,
    ReferenceRevokeOutcomeV2,
)


@pytest.mark.contract
def test_m02_reexports_the_m03_owned_c05_page() -> None:
    assert TechnicalDiscoveryPageV1.__module__.endswith(
        "validation_discovery.contracts.v1.discovery"
    )


@pytest.mark.contract
def test_publication_and_reference_contracts_are_strict_versioned_objects() -> None:
    for model in (M03PublicationFactV1, ReferenceRevokeOutcomeV2, ConnectorReadReferenceV1):
        schema = model.model_json_schema()
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert "schema_version" in schema["properties"]


@pytest.mark.contract
def test_event_payload_union_has_six_consumer_variants() -> None:
    payload_annotation = M03EventEnvelopeV1.model_fields["payload"].annotation
    assert len(get_args(payload_annotation)) == 6
