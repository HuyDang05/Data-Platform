"""Strict contract serialization and boundary tests."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer1_integration.m02_connector_adapters.contracts.v1 import (
    AdapterDescriptorRequestV1,
    AdapterDescriptorV1,
    ReaderPageV1,
    TechnicalDiscoveryV1,
)

ROOT = Path("specs/l1-m02-connector-adapters/contracts/examples")


def _example(name: str) -> dict[str, object]:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def test_contract_examples_round_trip_strictly() -> None:
    for model, name in (
        (AdapterDescriptorV1, "adapter-descriptor-v1.json"),
        (AdapterDescriptorRequestV1, "adapter-descriptor-request-v1.json"),
        (TechnicalDiscoveryV1, "technical-discovery-v1.json"),
        (ReaderPageV1, "public-connector-sdk-v1.json"),
    ):
        value = model.model_validate(_example(name))
        assert model.model_validate_json(value.model_dump_json()) == value


def test_wrong_field_and_payload_boundary_are_rejected() -> None:
    descriptor = _example("adapter-descriptor-v1.json")
    descriptor["unknown"] = True
    with pytest.raises(ValidationError):
        AdapterDescriptorV1.model_validate(descriptor)
    discovery = _example("technical-discovery-v1.json")
    discovery["items"][0]["payload"] = []  # type: ignore[index]
    with pytest.raises(ValidationError):
        TechnicalDiscoveryV1.model_validate(discovery)


def test_cursor_must_match_discovery_boundary() -> None:
    discovery = _example("technical-discovery-v1.json")
    cursor = _example("provider-cursor-v1.json")
    cursor["run_id"] = "018f0000-0000-7000-8000-000000000099"
    discovery["next_cursor"] = cursor
    with pytest.raises(ValidationError, match="another discovery"):
        TechnicalDiscoveryV1.model_validate(discovery)
