"""v4 index HTTP: start, poll, index-state; task-v2 remains reference-only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v4.router import mount_layer1_v4_routes
from data_platform.layer1.contracts.v4.index import (
    DocumentIndexStateResponse,
    IndexRun,
    IndexRunAccepted,
    Layer1OperationTaskV2,
)
from data_platform.layer1.domain.document_index import DocumentIndexState, DocumentRole
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 19, 8, 0, tzinfo=UTC)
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
            "compose_project": "data-platform-f004-index-contract",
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
    start.execute.return_value = IndexRunAccepted(run_id=RUN_ID, reused=False)
    get_run = MagicMock()
    get_run.execute.return_value = IndexRun(
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        document_asset_id=ASSET_ID,
        document_asset_version=1,
        state="queued",
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
    )
    get_state = MagicMock()
    get_state.execute.return_value = DocumentIndexStateResponse(
        document_asset_id=ASSET_ID,
        document_role=DocumentRole.DATA_DICTIONARY,
        state=DocumentIndexState.INDEXING,
        last_index_run_id=RUN_ID,
    )
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v4_routes(
        app,
        start_index_document=start,
        get_index_run=get_run,
        get_document_index_state=get_state,
    )
    return TestClient(app), start, get_run, get_state


def _headers(idempotency_key: str = "f004-index-0001") -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key=idempotency_key),
        "Authorization": "Bearer token-test-value",
    }


@pytest.mark.contract
def test_v4_index_start_poll_and_state_routes(tmp_path: Path) -> None:
    client, start, get_run, get_state = _client(tmp_path)
    accepted = client.post(
        f"/api/v4/documents/{ASSET_ID}/index",
        headers=_headers(),
        json={"schema_version": "4.0", "document_asset_version": 1},
    )
    assert accepted.status_code == 202
    assert accepted.json()["run_id"] == str(RUN_ID)
    polled = client.get(f"/api/v4/index-runs/{RUN_ID}", headers=_headers())
    assert polled.status_code == 200
    assert polled.json()["operation"] == "index_document"
    state = client.get(f"/api/v4/documents/{ASSET_ID}/index-state", headers=_headers())
    assert state.status_code == 200
    assert state.json()["state"] == "INDEXING"
    start.execute.assert_called_once()
    get_run.execute.assert_called_once()
    get_state.execute.assert_called_once()


@pytest.mark.contract
def test_task_v2_schema_forbids_file_payload() -> None:
    dumped = Layer1OperationTaskV2.model_json_schema()
    properties = dumped["properties"]
    assert "content" not in properties
    assert "text" not in properties
    assert "payload" not in properties
    deadline = NOW + timedelta(minutes=5)
    message = Layer1OperationTaskV2(
        schema_version="2.0",
        producer="data-platform-api",
        operation="index_document",
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        document_asset_id=ASSET_ID,
        document_asset_version=1,
        content_checksum="a" * 64,
        indexing_policy_version="indexing-policy-f004-v1",
        configuration_version=1,
        environment_id="data-platform-dev",
        tenant_id="local-demo",
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f004-index-0001",
        request_checksum="b" * 64,
        published_at=NOW,
        deadline_at=deadline,
    )
    assert "content" not in message.model_dump()
