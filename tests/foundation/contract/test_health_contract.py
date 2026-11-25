"""Contract tests for public foundation health and error envelopes."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.application.ports.health import HealthProbeResult
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.shared.contracts.errors import ErrorEnvelope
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


@pytest.mark.contract
def test_health_response_matches_model_and_propagates_correlation() -> None:
    response = _client().get("/health", headers={"X-Correlation-ID": str(CORRELATION_ID)})
    payload = response.json()

    assert response.status_code == 200
    assert response.headers["X-Correlation-ID"] == str(CORRELATION_ID)
    assert payload["correlation_id"] == str(CORRELATION_ID)
    assert set(payload["checks"]) == {"operational_database", "migration", "broker"}
    assert payload["application"]["supported_migration_heads"] == ["f000_0001"]
    assert payload["scope"] == {
        "worker_execution_checked": False,
        "layer3_curated_status": "NOT_CONFIGURED",
        "layer3_graph_status": "NOT_CONFIGURED",
        "layer3_catalog_status": "NOT_CONFIGURED",
        "layer3_catalog_publish_to_receipt_lag_ms": None,
        "layer3_catalog_publish_to_current_lag_ms": None,
        "layer3_catalog_store_health": {},
    }


@pytest.mark.contract
def test_invalid_correlation_uses_standard_error() -> None:
    invalid = _client().get("/health", headers={"X-Correlation-ID": "not-a-uuid"})
    payload = invalid.json()

    assert invalid.status_code == 400
    assert UUID(invalid.headers["X-Correlation-ID"]) == UUID(payload["correlation_id"])
    assert set(payload) == set(ErrorEnvelope.model_json_schema()["properties"])
    assert payload["code"] == "INVALID_CORRELATION_ID"
    assert payload["details"] == {"field": "X-Correlation-ID"}


@pytest.mark.contract
def test_generated_docs_publish_health_contract() -> None:
    generated = _client().get("/openapi.json").json()
    operation = generated["paths"]["/health"]["get"]

    assert operation["operationId"] == "getHealth"
    assert set(operation["responses"]) == {"200", "400", "503"}
    assert operation["security"] == []
    assert _client().get("/docs").status_code == 200


@pytest.mark.contract
def test_typed_and_validation_errors_use_the_safe_envelope() -> None:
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
                "current_revision": "unknown_revision",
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
    assert "unsafe" not in typed.json()["details"]
    assert typed.json()["correlation_id"] == str(CORRELATION_ID)
    assert validation.status_code == 422
    assert validation.json()["code"] == "VALIDATION_ERROR"
