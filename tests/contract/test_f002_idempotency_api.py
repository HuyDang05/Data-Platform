"""Phase 9 public discovery idempotency and conflict contract tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.foundation.api.errors import platform_error_handler
from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.api.v2.router import router
from data_platform.layer1.application.use_cases.start_operation import StartOperationResult
from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import PlatformError

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CONTEXT = AccessContext(
    "test-env",
    "tenant-one",
    "contract-test",
    UUID("33333333-3333-4333-8333-333333333333"),
)


def _client(start: MagicMock) -> TestClient:
    app = FastAPI()
    app.state.clock = FixedClock(NOW)
    app.state.start_discovery_v2 = start
    app.dependency_overrides[require_layer1_access] = lambda: CONTEXT
    app.add_exception_handler(PlatformError, platform_error_handler)  # type: ignore[arg-type]
    app.include_router(router)
    return TestClient(app)


def _run() -> OperationRun:
    return OperationRun.queued(
        tenant_id=CONTEXT.tenant_id,
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=2),
        run_id=RUN_ID,
    )


@pytest.mark.contract
def test_same_key_replay_returns_same_logical_run_with_200() -> None:
    start = MagicMock()
    start.execute.side_effect = (
        StartOperationResult(_run(), True),
        StartOperationResult(_run(), False),
    )
    client = _client(start)
    url = f"/api/v2/sources/{SOURCE_ID}/discoveries"
    headers = {"Idempotency-Key": "pdf-discovery-same"}

    accepted = client.post(url, headers=headers)
    replayed = client.post(url, headers=headers)

    assert accepted.status_code == 202
    assert replayed.status_code == 200
    assert accepted.json()["run_id"] == replayed.json()["run_id"] == str(RUN_ID)


@pytest.mark.contract
@pytest.mark.parametrize(
    ("message", "details"),
    (
        ("Idempotency key was used for different discovery input", {"field": "idempotency_key"}),
        (
            "A discovery is already active for different input",
            {"field": "idempotency_key", "run_id": str(RUN_ID)},
        ),
    ),
)
def test_mismatched_key_reuse_and_active_input_conflict_return_safe_409(
    message: str, details: dict[str, str]
) -> None:
    start = MagicMock()
    start.execute.side_effect = ConflictError(message, details=details)
    response = _client(start).post(
        f"/api/v2/sources/{SOURCE_ID}/discoveries",
        headers={"Idempotency-Key": "pdf-discovery-conflict"},
    )

    assert response.status_code == 409
    body = response.json()
    assert body["schema_version"] == "2.0"
    assert body["code"] == "CONFLICT"
    assert body["retryable"] is False
    assert body["details"] == details
    assert "traceback" not in response.text.lower()
