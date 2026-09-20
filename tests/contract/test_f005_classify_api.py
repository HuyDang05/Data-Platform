"""v5 classify HTTP: start, poll, proposal; task-v3 remains reference-only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v5.router import mount_layer1_v5_routes
from data_platform.layer1.contracts.v5.classification import (
    ClassificationRunAccepted,
    ClassificationRunResponse,
    Layer1OperationTaskV3,
)
from data_platform.layer1.domain.classification import ClassificationMode, ClassificationStage
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
RUN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SOURCE_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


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
            "compose_project": "data-platform-f005-classify-contract",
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


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock, MagicMock]:
    start = MagicMock()
    start.execute.return_value = ClassificationRunAccepted(
        run_id=RUN_ID, reused=False, stage=ClassificationStage.QUEUED
    )
    get_run = MagicMock()
    get_run.execute.return_value = ClassificationRunResponse(
        run_id=RUN_ID,
        tenant_id="synthetic-tenant",
        asset_id=ASSET_ID,
        asset_version=1,
        classification_mode=ClassificationMode.RULE_ONLY,
        effective_mode=ClassificationMode.RULE_ONLY,
        degraded_execution=False,
        stage=ClassificationStage.QUEUED,
        input_fingerprint="a" * 64,
        policy_version="classification-policy-f005-v1",
        operation_state="queued",
        created_at=NOW,
    )
    get_proposal = MagicMock()
    get_proposal.execute.return_value = {
        "schema_version": "5.0",
        "producer": "data-platform-api",
        "proposal_id": str(UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")),
        "run_id": str(RUN_ID),
        "tenant_id": "synthetic-tenant",
        "asset_id": str(ASSET_ID),
        "asset_version": 1,
        "state": "PROPOSED",
        "classification_mode": "RULE_ONLY",
        "effective_mode": "RULE_ONLY",
        "degraded_execution": False,
        "input_fingerprint": "a" * 64,
        "policy_version": "classification-policy-f005-v1",
        "claims": [],
        "conflicts": [],
        "route": {"recommendation": "PENDING_REVIEW", "reason_code": "BELOW_PROVISIONAL"},
        "created_at": "2026-09-20T08:00:00Z",
    }
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v5_routes(
        app,
        start_classification=start,
        get_classification_run=get_run,
        get_classification_proposal=get_proposal,
    )
    return TestClient(app), start, get_run, get_proposal


def _headers(idempotency_key: str = "f005-classify-0001") -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key=idempotency_key),
        "Authorization": "Bearer token-test-value",
    }


@pytest.mark.contract
def test_v5_classify_start_poll_and_proposal_routes(tmp_path: Path) -> None:
    client, start, get_run, get_proposal = _client(tmp_path)
    accepted = client.post(
        f"/api/v5/assets/{ASSET_ID}/classifications",
        headers=_headers(),
        json={
            "schema_version": "5.0",
            "asset_version": 1,
            "classification_mode": "RULE_ONLY",
        },
    )
    assert accepted.status_code == 202
    assert accepted.json()["run_id"] == str(RUN_ID)
    polled = client.get(f"/api/v5/classification-runs/{RUN_ID}", headers=_headers())
    assert polled.status_code == 200
    assert polled.json()["classification_mode"] == "RULE_ONLY"
    proposal = client.get(
        f"/api/v5/classification-runs/{RUN_ID}/proposal", headers=_headers()
    )
    assert proposal.status_code == 200
    assert proposal.json()["state"] == "PROPOSED"
    start.execute.assert_called_once()
    get_run.execute.assert_called_once()
    get_proposal.execute.assert_called_once()


@pytest.mark.contract
def test_classify_without_asset_version_is_rejected(tmp_path: Path) -> None:
    client, _, _, _ = _client(tmp_path)
    response = client.post(
        f"/api/v5/assets/{ASSET_ID}/classifications",
        headers=_headers(),
        json={"schema_version": "5.0", "classification_mode": "RULE_ONLY"},
    )
    assert response.status_code == 422


@pytest.mark.contract
def test_task_v3_schema_forbids_payload_samples() -> None:
    dumped = Layer1OperationTaskV3.model_json_schema()
    properties = dumped["properties"]
    assert "content" not in properties
    assert "sample" not in properties
    assert "prompt" not in properties
    deadline = NOW + timedelta(minutes=5)
    message = Layer1OperationTaskV3(
        schema_version="3.0",
        producer="data-platform-api",
        operation="classify_asset",
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        asset_id=ASSET_ID,
        asset_version=1,
        classification_mode=ClassificationMode.RULE_ONLY,
        classification_policy_version="classification-policy-f005-v1",
        input_fingerprint="a" * 64,
        configuration_version=1,
        environment_id="data-platform-dev",
        tenant_id="local-demo",
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f005-classify-0001",
        request_checksum="b" * 64,
        published_at=NOW,
        deadline_at=deadline,
    )
    assert "content" not in message.model_dump()
    assert "sample" not in message.model_dump()
