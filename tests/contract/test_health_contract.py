"""Contract tests for the public F000 health and error envelopes."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
import yaml  # type: ignore[import-untyped]
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.application.ports.health import HealthProbeResult
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import PlatformError

NOW = datetime(2026, 9, 10, 9, 0, tzinfo=UTC)
CORRELATION_ID = UUID("1abcc6f0-3adc-4f66-9ffd-dedc36463af7")


class _Probe:
    def __init__(self, result: HealthProbeResult) -> None:
        self._result = result

    def check(self) -> HealthProbeResult:
        return self._result


def _build() -> ApplicationBuild:
    return ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="a" * 40,
        built_at=NOW,
        supported_migration_heads=frozenset({"f000_0001"}),
    )


def _client() -> TestClient:
    health = GetHealth(
        operational_database_probe=_Probe(HealthProbeResult("up", 3)),
        migration_probe=_Probe(HealthProbeResult("compatible", 4)),
        broker_probe=_Probe(HealthProbeResult("up", 2)),
        build=_build(),
        clock=FixedClock(NOW),
        check_timeout_seconds=0.5,
        overall_timeout_seconds=1.0,
    )
    return TestClient(create_app(health_use_case=health, clock=FixedClock(NOW)))


def _canonical_openapi() -> dict[str, Any]:
    path = Path("specs/001-project-bootstrap/contracts/openapi.yaml")
    return cast(dict[str, Any], yaml.safe_load(path.read_text(encoding="utf-8")))


@pytest.mark.contract
def test_health_response_matches_canonical_schema_and_propagates_correlation() -> None:
    response = _client().get("/health", headers={"X-Correlation-ID": str(CORRELATION_ID)})
    payload = response.json()
    canonical = _canonical_openapi()
    schema = canonical["components"]["schemas"]["HealthResponse"]

    assert response.status_code == 200
    assert response.headers["X-Correlation-ID"] == str(CORRELATION_ID)
    assert payload["correlation_id"] == str(CORRELATION_ID)
    assert set(payload) == set(schema["required"])
    assert set(payload["checks"]) == {"operational_database", "migration", "broker"}
    assert payload["application"] == {
        "name": "data-platform",
        "version": "0.1.0",
        "source_revision": "a" * 40,
        "supported_migration_heads": ["f000_0001"],
    }
    assert payload["scope"] == {
        "worker_execution_checked": False,
        "crm_provisioning_checked": False,
    }


@pytest.mark.contract
def test_missing_correlation_is_generated_and_invalid_value_uses_standard_error() -> None:
    generated = _client().get("/health")
    generated_id = UUID(generated.headers["X-Correlation-ID"])

    assert generated.json()["correlation_id"] == str(generated_id)

    invalid = _client().get("/health", headers={"X-Correlation-ID": "not-a-uuid"})
    payload = invalid.json()
    error_schema = _canonical_openapi()["components"]["schemas"]["StandardError"]

    assert invalid.status_code == 400
    assert UUID(invalid.headers["X-Correlation-ID"]) == UUID(payload["correlation_id"])
    assert set(payload) == set(error_schema["required"])
    assert payload["code"] == "INVALID_CORRELATION_ID"
    assert payload["details"] == {"field": "X-Correlation-ID"}


@pytest.mark.contract
def test_generated_docs_publish_health_200_503_and_common_error_contracts() -> None:
    canonical_operation = _canonical_openapi()["paths"]["/health"]["get"]
    generated = _client().get("/openapi.json").json()
    generated_operation = generated["paths"]["/health"]["get"]
    generated_health_ref = generated_operation["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"]
    generated_health_schema = generated["components"]["schemas"][
        generated_health_ref.rsplit("/", 1)[-1]
    ]

    assert generated_operation["operationId"] == canonical_operation["operationId"]
    assert set(generated_operation["responses"]) == {"200", "400", "503"}
    assert generated_operation["security"] == []
    assert set(generated_health_schema["required"]) == set(
        _canonical_openapi()["components"]["schemas"]["HealthResponse"]["required"]
    )
    assert _client().get("/docs").status_code == 200


@pytest.mark.contract
def test_typed_and_framework_validation_errors_use_the_same_safe_envelope() -> None:
    app = create_app(clock=FixedClock(NOW))

    @app.get("/_contract/typed")
    def typed_failure() -> None:
        task_id = "c21f0387-62ca-4cbd-a4ca-a654bdab69e0"
        raise PlatformError(
            code="DEPENDENCY_UNAVAILABLE",
            message="Dependency is unavailable",
            retryable=True,
            details={
                "dependency": "broker",
                "current_revision": "f999_0001",
                "expected_revision": "f000_0001",
                "task_id": task_id,
                "status_url": f"/api/v1/smoke-runs/{task_id}",
                "unsafe": "must-not-escape",
            },
        )

    @app.get("/_contract/validation")
    def validation_failure(count: int) -> int:
        return count

    client = TestClient(app)
    typed = client.get("/_contract/typed", headers={"X-Correlation-ID": str(CORRELATION_ID)})
    validation = client.get("/_contract/validation", params={"count": "invalid"})

    assert typed.status_code == 503
    assert typed.json()["details"] == {
        "dependency": "broker",
        "current_revision": "f999_0001",
        "expected_revision": "f000_0001",
        "task_id": "c21f0387-62ca-4cbd-a4ca-a654bdab69e0",
        "status_url": "/api/v1/smoke-runs/c21f0387-62ca-4cbd-a4ca-a654bdab69e0",
    }
    assert typed.json()["correlation_id"] == str(CORRELATION_ID)
    assert validation.status_code == 422
    assert validation.json()["code"] == "VALIDATION_ERROR"
    assert set(validation.json()["details"]) == {"field"}
