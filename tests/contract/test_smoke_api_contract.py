"""Public smoke HTTP contract tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
import yaml  # type: ignore[import-untyped]
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.application.use_cases.smoke import SubmitSmokeResult
from data_platform.foundation.contracts.health import ApplicationBuild
from data_platform.foundation.contracts.smoke import SmokePayload, SmokeRunRequest, SmokeRunResponse
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import PlatformError

NOW = datetime(2026, 9, 10, 12, 0, tzinfo=UTC)
TASK_ID = UUID("11111111-1111-4111-8111-111111111111")
CORRELATION_ID = UUID("22222222-2222-4222-8222-222222222222")


def _openapi() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        yaml.safe_load(
            Path("specs/001-project-bootstrap/contracts/openapi.yaml").read_text(encoding="utf-8")
        ),
    )


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    paths = {}
    for name in ("operational", "crm", "token"):
        path = secret_root / name
        path.write_text(f"{name}-secret-value", encoding="utf-8")
        paths[name] = path
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "test",
            "environment_id": "f000-test",
            "tenant_id": "synthetic-tenant",
            "compose_project": "data-platform-test-contract",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform",
            },
            "crm_identity": {"host": "crm-db", "port": 5432, "database": "crm"},
            "operational_user": "platform_app",
            "crm_user": "crm_app",
            "secret_root": secret_root,
            "operational_password_file": paths["operational"],
            "crm_password_file": paths["crm"],
            "dev_token_file": paths["token"],
            "broker_url": "redis://redis:6379/0",
        }
    )


def _run() -> SmokeRunResponse:
    return SmokeRunResponse(
        task_id=TASK_ID,
        state="queued",
        dispatch_state="published",
        idempotency_key="contract-key-0001",
        input_sha256="a" * 64,
        correlation_id=CORRELATION_ID,
        environment_id="f000-test",
        tenant_id="synthetic-tenant",
        execution_attempt_count=0,
        dispatch_attempt_count=1,
        deadline_at=NOW + timedelta(seconds=60),
        created_at=NOW,
        updated_at=NOW,
        build=ApplicationBuild(
            name="data-platform",
            version="0.1.0",
            source_revision="b" * 40,
            supported_migration_heads=("f000_0001",),
        ),
        result=None,
        error=None,
    )


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock]:
    submit = MagicMock()
    submit.execute.side_effect = [
        SubmitSmokeResult(_run(), True),
        SubmitSmokeResult(_run(), False),
    ]
    get = MagicMock()
    get.execute.return_value = _run()
    app = create_app(
        submit_smoke=submit,
        get_smoke=get,
        settings=_settings(tmp_path),
        clock=FixedClock(NOW),
    )
    return TestClient(app), submit, get


def _headers() -> dict[str, str]:
    return {
        "Authorization": "Bearer token-secret-value",
        "X-Environment-ID": "f000-test",
        "X-Tenant-ID": "synthetic-tenant",
        "Idempotency-Key": "contract-key-0001",
        "X-Correlation-ID": str(CORRELATION_ID),
    }


@pytest.mark.contract
def test_request_models_reject_unknown_fields_and_unsupported_versions() -> None:
    valid = {
        "schema_version": "1.0",
        "producer": "developer-cli",
        "payload": {"probe": "ping", "nonce": "11111111-1111-4111-8111-111111111111"},
    }
    assert SmokeRunRequest.model_validate(valid).payload == SmokePayload(
        probe="ping",
        nonce=UUID(valid["payload"]["nonce"]),  # type: ignore[index]
    )

    with pytest.raises(ValueError):
        SmokeRunRequest.model_validate({**valid, "unknown": True})
    with pytest.raises(ValueError):
        SmokeRunRequest.model_validate({**valid, "schema_version": "2.0"})
    with pytest.raises(ValueError):
        SmokeRunRequest.model_validate(
            {**valid, "payload": {"probe": "other", "nonce": UUID(int=0)}}
        )


@pytest.mark.contract
def test_reviewed_post_and_get_publish_all_required_status_codes() -> None:
    paths = _openapi()["paths"]
    assert set(paths["/api/v1/smoke-runs"]["post"]["responses"]) == {
        "200",
        "202",
        "400",
        "401",
        "403",
        "409",
        "422",
        "503",
    }
    assert set(paths["/api/v1/smoke-runs/{task_id}"]["get"]["responses"]) == {
        "200",
        "400",
        "401",
        "403",
        "404",
        "503",
    }
    response_schema = _openapi()["components"]["schemas"]["SmokeRun"]
    assert {
        "result",
        "error",
        "execution_attempt_count",
        "dispatch_attempt_count",
        "deadline_at",
    }.issubset(response_schema["required"])


@pytest.mark.contract
def test_post_get_and_reuse_responses_match_headers_and_statuses(tmp_path: Path) -> None:
    client, submit, get = _client(tmp_path)
    body = {
        "schema_version": "1.0",
        "producer": "contract-test",
        "payload": {"probe": "ping", "nonce": str(UUID(int=7))},
    }

    accepted = client.post("/api/v1/smoke-runs", headers=_headers(), json=body)
    reused = client.post("/api/v1/smoke-runs", headers=_headers(), json=body)
    observed = client.get(f"/api/v1/smoke-runs/{TASK_ID}", headers=_headers())

    assert accepted.status_code == 202
    assert reused.status_code == 200
    assert observed.status_code == 200
    assert accepted.headers["Location"] == f"/api/v1/smoke-runs/{TASK_ID}"
    assert accepted.headers["X-Correlation-ID"] == str(CORRELATION_ID)
    assert set(accepted.json()) == set(
        _openapi()["components"]["schemas"]["SmokeRun"]["properties"]
    )
    assert submit.call_count == 0
    assert submit.execute.call_count == 2
    assert get.execute.call_count == 1


@pytest.mark.contract
def test_auth_context_conflict_version_and_unknown_field_errors_are_standard(
    tmp_path: Path,
) -> None:
    client, submit, _ = _client(tmp_path)
    body = {
        "schema_version": "1.0",
        "producer": "contract-test",
        "payload": {"probe": "ping", "nonce": str(UUID(int=7))},
    }
    headers = _headers()
    headers.pop("Authorization")
    assert client.post("/api/v1/smoke-runs", headers=headers, json=body).status_code == 401

    denied = _headers()
    denied["X-Tenant-ID"] = "another-tenant"
    assert client.post("/api/v1/smoke-runs", headers=denied, json=body).status_code == 403

    assert (
        client.post(
            "/api/v1/smoke-runs", headers=_headers(), json={**body, "schema_version": "2.0"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/smoke-runs", headers=_headers(), json={**body, "unknown": True}
        ).status_code
        == 422
    )

    submit.execute.side_effect = PlatformError(
        code="IDEMPOTENCY_CONFLICT", message="Idempotency conflict", retryable=False
    )
    conflict = client.post("/api/v1/smoke-runs", headers=_headers(), json=body)
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
