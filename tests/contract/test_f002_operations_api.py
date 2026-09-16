"""F002/US2 public v2 operations API contracts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v2.router import mount_layer1_v2_routes
from data_platform.layer1.application.use_cases.start_operation import StartOperationResult
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v2.operations import (
    ConnectionTestResultV2,
    OperationRunV2,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 15, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    paths: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        path = secret_root / name
        path.write_text(f"{name}-test-value", encoding="utf-8")
        paths[name] = path
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "test",
            "environment_id": "f001-test",
            "tenant_id": "synthetic-tenant",
            "compose_project": "data-platform-f002-operations-contract",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform",
            },
            "crm_identity": {"host": "crm-db", "port": 5432, "database": "crm_dev"},
            "operational_user": "platform_app",
            "crm_user": "crm_reader",
            "secret_root": secret_root,
            "operational_password_file": paths["operational"],
            "crm_password_file": paths["crm"],
            "dev_token_file": paths["token"],
            "broker_url": "redis://redis:6379/0",
        }
    )


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock]:
    start_connection_test = MagicMock()
    get_operation_run = MagicMock()

    queued_run = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    )
    start_connection_test.execute.return_value = StartOperationResult(queued_run, True)

    get_operation_run.execute.return_value = OperationRunV2(
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        operation="connection_test",
        state="succeeded",
        configuration_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        attempts=1,
        created_at=NOW,
        started_at=NOW,
        completed_at=NOW,
        result=ConnectionTestResultV2(
            connected=True,
            tested_at=NOW,
            read_verification="VERIFIED_OBJECT",
        ),
    )

    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v2_routes(
        app,
        register_source=MagicMock(),
        list_sources=MagicMock(),
        get_source=MagicMock(),
        update_source_configuration=MagicMock(),
        update_discovery_scope=MagicMock(),
        start_connection_test=start_connection_test,
        get_operation_run=get_operation_run,
    )
    return TestClient(app), start_connection_test, get_operation_run


def _headers(idempotency_key: str = "test-idempotency-key") -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key=idempotency_key),
        "Authorization": "Bearer token-test-value",
    }


@pytest.mark.contract
def test_v2_operation_paths_match_reviewed_contract(tmp_path: Path) -> None:
    client, _, _ = _client(tmp_path)
    actual = cast(FastAPI, client.app).openapi()
    reviewed = yaml.safe_load(
        Path("specs/003-discover-pdf-collection/contracts/openapi.yaml").read_text(encoding="utf-8")
    )

    for path, method in (
        ("/api/v2/sources/{source_id}/connection-tests", "post"),
        ("/api/v2/operation-runs/{run_id}", "get"),
    ):
        assert (
            actual["paths"][path][method]["operationId"]
            == reviewed["paths"][path][method]["operationId"]
        )


@pytest.mark.contract
def test_start_connection_test_and_poll_run_contract(tmp_path: Path) -> None:
    client, start_connection_test, _get_operation_run = _client(tmp_path)

    # 1. Start connection test -> 202 Accepted
    response = client.post(
        f"/api/v2/sources/{SOURCE_ID}/connection-tests",
        headers=_headers("idemp-key-1"),
    )
    assert response.status_code == 202
    data = response.json()
    assert data["schema_version"] == "2.0"
    assert data["operation"] == "connection_test"
    assert data["state"] == "queued"
    assert data["run_id"] == str(RUN_ID)

    # 2. Replay with existing run -> 200 OK
    queued_run = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    )
    start_connection_test.execute.return_value = StartOperationResult(queued_run, False)
    replay_response = client.post(
        f"/api/v2/sources/{SOURCE_ID}/connection-tests",
        headers=_headers("idemp-key-1"),
    )
    assert replay_response.status_code == 200

    # 3. Poll run -> 200 OK with terminal result
    poll_response = client.get(f"/api/v2/operation-runs/{RUN_ID}", headers=_headers())
    assert poll_response.status_code == 200
    poll_data = poll_response.json()
    assert poll_data["schema_version"] == "2.0"
    assert poll_data["state"] == "succeeded"
    assert poll_data["result"]["result_type"] == "CONNECTION_TEST"
    assert poll_data["result"]["connected"] is True
    assert poll_data["result"]["read_verification"] == "VERIFIED_OBJECT"


@pytest.mark.contract
def test_poll_missing_run_returns_safe_v2_error(tmp_path: Path) -> None:
    client, _, get_operation_run = _client(tmp_path)
    get_operation_run.execute.side_effect = ResourceNotFoundError("Operation run not found")

    response = client.get(f"/api/v2/operation-runs/{RUN_ID}", headers=_headers())

    assert response.status_code == 404
    assert response.json()["schema_version"] == "2.0"
    assert response.json()["code"] == "NOT_FOUND"
    assert "traceback" not in response.text.lower()
