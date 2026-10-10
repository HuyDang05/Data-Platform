"""Generated OpenAPI and executable registry parity tests."""

from __future__ import annotations

import pytest
from scripts.verify_contracts import EXPECTED_PATHS, verify_contracts

from data_platform.foundation.api.app import create_app
from data_platform.foundation.contracts.health import HealthObservation
from data_platform.foundation.contracts.smoke import SmokeRunRequest, SmokeRunResponse


@pytest.mark.contract
def test_generated_examples_validate_against_runtime_models() -> None:
    generated = create_app().openapi()
    health = generated["components"]["schemas"]["HealthObservation"]["examples"][0]
    request = generated["components"]["schemas"]["SmokeRunRequest"]["examples"][0]
    response = generated["components"]["schemas"]["SmokeRunResponse"]["examples"][0]

    assert HealthObservation.model_validate(health).schema_version == "1.0"
    assert SmokeRunRequest.model_validate(request).schema_version == "1.0"
    assert SmokeRunResponse.model_validate(response).schema_version == "1.0"


@pytest.mark.contract
def test_runtime_openapi_matches_foundation_registry() -> None:
    generated = create_app().openapi()
    report = verify_contracts()

    assert frozenset(generated["paths"]) == EXPECTED_PATHS
    assert report.status == "passed"
    assert {
        generated["paths"]["/api/v1/smoke-runs"]["post"]["operationId"],
        generated["paths"]["/api/v1/smoke-runs/{task_id}"]["get"]["operationId"],
    } == {"submitSmokeRun", "getSmokeRun"}
