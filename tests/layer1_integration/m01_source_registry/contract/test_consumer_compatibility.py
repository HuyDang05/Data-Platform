"""Public model compatibility for M02, M03, and L5 fixtures."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer1_integration.contracts.v1 import (
    SourceConfigVersionV1,
    SourceRegistrationV1,
)

ROOT = Path("specs/l1-m01-source-registry/contracts/examples")


def test_l1_c01_fixture_round_trips_for_consumers() -> None:
    payload = json.loads((ROOT / "source-registration-v1.examples.json").read_text())["valid"][0]
    model = SourceRegistrationV1.model_validate(payload)
    assert model.model_dump(mode="json")["schema_version"] == "1.0"


@pytest.mark.parametrize(
    "payload",
    json.loads((ROOT / "source-config-version-v1.examples.json").read_text())["valid"],
)
def test_l1_c02_six_type_fixtures_round_trip(payload: dict[str, object]) -> None:
    assert SourceConfigVersionV1.model_validate(payload).model_dump(mode="json")


def test_unknown_fields_and_versions_are_rejected() -> None:
    payload = json.loads((ROOT / "source-registration-v1.examples.json").read_text())["valid"][0]
    with pytest.raises(ValidationError):
        SourceRegistrationV1.model_validate({**payload, "schema_version": "2.0"})
    with pytest.raises(ValidationError):
        SourceRegistrationV1.model_validate({**payload, "password": "never"})


def test_historical_null_pin_remains_readable() -> None:
    payload = json.loads((ROOT / "source-config-version-v1.examples.json").read_text())["valid"][0]
    payload.pop("adapter_pin", None)
    assert SourceConfigVersionV1.model_validate(payload).adapter_pin is None
