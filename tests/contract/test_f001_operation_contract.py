"""US4 HTTP and reference-only operation message contract tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from data_platform.foundation.api.app import create_app
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.application.use_cases.start_operation import StartOperationResult
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")


class _Secret:
    def get_secret_value(self) -> str:
        return "local-test-token"


class _Settings:
    environment_id = "f001-test"
    tenant_id = "synthetic-tenant"

    def development_token(self) -> _Secret:
        return _Secret()


def _run() -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )


def _client() -> tuple[TestClient, MagicMock, MagicMock]:
    start = MagicMock()
    start.execute.return_value = StartOperationResult(_run(), True)
    get_run = MagicMock()
    from data_platform.layer1.application.use_cases.queries import operation_run_contract

    get_run.execute.return_value = operation_run_contract(_run())
    app = create_app(settings=cast(Any, _Settings()), clock=FixedClock(NOW))
    mount_source_registry_routes(
        app,
        register_source=MagicMock(),
        list_sources=MagicMock(),
        get_source=MagicMock(),
        start_discovery=start,
        get_operation_run=get_run,
    )
    return TestClient(app), start, get_run


def _message(**changes: object) -> dict[str, object]:
    value: dict[str, object] = {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "discovery",
        "run_id": str(RUN_ID),
        "source_id": str(SOURCE_ID),
        "configuration_version": 1,
        "scope_version": 1,
        "environment_id": "f001-test",
        "tenant_id": "synthetic-tenant",
        "correlation_id": str(CORRELATION_ID),
        "idempotency_key": "discovery:contract",
        "request_checksum": "a" * 64,
        "published_at": NOW.isoformat(),
        "deadline_at": (NOW + timedelta(seconds=120)).isoformat(),
    }
    value.update(changes)
    return value


@pytest.mark.contract
def test_discovery_and_operation_status_routes_match_reviewed_openapi() -> None:
    client, _, _ = _client()
    actual = cast(FastAPI, client.app).openapi()
    reviewed = yaml.safe_load(
        Path("specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )["paths"]

    for path, method in (
        ("/api/v1/sources/{source_id}/discoveries", "post"),
        ("/api/v1/operation-runs/{run_id}", "get"),
    ):
        assert actual["paths"][path][method]["operationId"] == reviewed[path][method]["operationId"]
        assert set(actual["paths"][path][method]["responses"]) == set(
            reviewed[path][method]["responses"]
        )


@pytest.mark.contract
def test_discovery_submit_is_async_and_operation_run_is_tenant_scoped() -> None:
    client, start, get_run = _client()
    headers = layer1_headers(idempotency_key="discovery:contract")

    accepted = client.post(f"/api/v1/sources/{SOURCE_ID}/discoveries", headers=headers)
    observed = client.get(f"/api/v1/operation-runs/{RUN_ID}", headers=headers)
    start.execute.return_value = StartOperationResult(_run(), False)
    existing = client.post(f"/api/v1/sources/{SOURCE_ID}/discoveries", headers=headers)

    assert accepted.status_code == 202 and accepted.json()["state"] == "queued"
    assert observed.status_code == 200 and observed.json()["run_id"] == str(RUN_ID)
    assert existing.status_code == 200
    start.execute.assert_called()
    get_run.execute.assert_called_once()


@pytest.mark.contract
def test_operation_message_accepts_exact_v1_and_rejects_invalid_variants() -> None:
    parsed = Layer1OperationTaskV1.model_validate(_message())
    assert parsed.operation == "discovery" and parsed.scope_version == 1

    invalid_messages = (
        _message(schema_version="2.0"),
        _message(request_checksum="not-a-checksum"),
        _message(scope_version=None),
        _message(unexpected="field"),
        _message(deadline_at=NOW.isoformat()),
    )
    for invalid in invalid_messages:
        with pytest.raises(ValidationError):
            Layer1OperationTaskV1.model_validate(invalid)
