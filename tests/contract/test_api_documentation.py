"""Swagger examples and public contract version parity for F000."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from data_platform.foundation.api.app import create_app
from data_platform.foundation.contracts.health import HealthObservation
from data_platform.foundation.contracts.smoke import SmokeRunRequest, SmokeRunResponse


def _reviewed() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        yaml.safe_load(
            Path("specs/001-project-bootstrap/contracts/openapi.yaml").read_text(encoding="utf-8")
        ),
    )


@pytest.mark.contract
def test_generated_health_example_matches_reviewed_contract_and_model() -> None:
    generated = create_app().openapi()
    reviewed = _reviewed()
    generated_example = generated["components"]["schemas"]["HealthObservation"]["examples"][0]
    reviewed_example = reviewed["components"]["schemas"]["HealthResponse"]["examples"][0]

    assert generated_example == reviewed_example
    assert HealthObservation.model_validate(generated_example).schema_version == "1.0"
    assert generated["info"]["version"] == reviewed["info"]["version"] == "0.1.0"


@pytest.mark.contract
def test_generated_smoke_examples_match_reviewed_contract_and_models() -> None:
    generated = create_app().openapi()
    reviewed = _reviewed()
    generated_request = generated["components"]["schemas"]["SmokeRunRequest"]["examples"][0]
    reviewed_request = reviewed["components"]["schemas"]["SmokeRunRequest"]["examples"][0]
    generated_response = generated["components"]["schemas"]["SmokeRunResponse"]["examples"][0]
    reviewed_response = reviewed["components"]["schemas"]["SmokeRun"]["examples"][0]

    assert generated_request == reviewed_request
    assert generated_response == reviewed_response
    assert SmokeRunRequest.model_validate(generated_request).schema_version == "1.0"
    assert SmokeRunResponse.model_validate(generated_response).schema_version == "1.0"
    assert {
        generated["paths"]["/api/v1/smoke-runs"]["post"]["operationId"],
        generated["paths"]["/api/v1/smoke-runs/{task_id}"]["get"]["operationId"],
    } == {"submitSmokeRun", "getSmokeRun"}
