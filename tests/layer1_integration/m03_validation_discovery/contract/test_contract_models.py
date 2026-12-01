"""Exercise strict runtime models against reviewed examples."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    ConnectorReadReferenceV1,
    DiscoveryResultV1,
    M03EventEnvelopeV1,
    M03PublicationFactV1,
    ObservedHealthV1,
    ReferenceRevokeOutcomeV2,
    SourceManifestV1,
    TechnicalDiscoveryPageV1,
    ValidationResultV1,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v2 import ProblemDetailsV2

EXAMPLE_ROOT = (
    Path(__file__).resolve().parents[4]
    / "specs"
    / "l1-m03-validation-discovery"
    / "contracts"
    / "examples"
)


def _load(name: str) -> dict[str, Any]:
    value = json.loads((EXAMPLE_ROOT / name).read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


@pytest.mark.contract
def test_reviewed_examples_round_trip_through_runtime_models() -> None:
    runs = _load("run-results-v1.json")
    publication = _load("publication-coordination-v1.json")
    fixtures = (
        (ValidationResultV1, runs["validation"]),
        (DiscoveryResultV1, runs["discovery"]),
        (TechnicalDiscoveryPageV1, _load("technical-discovery-page-v1.json")),
        (ObservedHealthV1, _load("observed-health-v1.json")),
        (SourceManifestV1, _load("source-manifest-v1.json")),
        (ConnectorReadReferenceV1, _load("connector-read-reference-v1.json")),
        (M03PublicationFactV1, publication["publication_fact"]),
        (ReferenceRevokeOutcomeV2, publication["revoke_outcome_v2"]),
        (ProblemDetailsV2, _load("problem-details-v2.json")),
    )
    for model, payload in fixtures:
        parsed = model.model_validate(payload)
        assert model.model_validate(parsed.model_dump(by_alias=True)) == parsed


@pytest.mark.contract
def test_all_six_event_variants_round_trip() -> None:
    events = _load("event-envelope-v1.json")["events"]
    assert isinstance(events, list)
    assert {M03EventEnvelopeV1.model_validate(item).payload.kind for item in events} == {
        "VALIDATION_COMPLETED",
        "DISCOVERY_COMPLETED",
        "MANIFEST_PUBLISHED",
        "CHANGE_DETECTED",
        "REFERENCE_REVOKED",
        "STATUS_CHANGED",
    }


@pytest.mark.contract
def test_models_reject_unknown_fields_and_event_mismatch() -> None:
    payload = _load("observed-health-v1.json")
    payload["credential"] = "must-not-pass"
    with pytest.raises(ValidationError):
        ObservedHealthV1.model_validate(payload)

    event = _load("event-envelope-v1.json")["events"][0]
    event["event_type"] = "layer1.source.status-changed.v1"
    with pytest.raises(ValidationError, match="do not match"):
        M03EventEnvelopeV1.model_validate(event)
