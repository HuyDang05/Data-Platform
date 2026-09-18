"""F003/US5 v3 query, cancel, filter, provenance, and redacted error contracts."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.openapi.utils import get_openapi
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v3.router import mount_layer1_v3_routes
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperationResult
from data_platform.layer1.contracts.v3.assets import AssetSummaryV3, VersionComparisonV3
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import redact_public_text
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
ASSET_ID = UUID("55555555-5555-4555-8555-555555555555")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)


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
            "compose_project": "data-platform-f003-query-contract",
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


def _run(*, failed: bool = False) -> OperationRun:
    queued = OperationRun.queued(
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
    running = queued.start(execution_token=RUN_ID, now=NOW)
    if failed:
        return running.fail(
            code="AUTH_ERROR",
            message="upstream password=super-secret token=abcd failed",
            retryable=False,
            now=NOW,
        )
    return running


def _client(**state: object) -> tuple[TestClient, Path]:
    root = Path(".pytest-tmp-f003-query")
    if root.exists():
        shutil.rmtree(root)
    root.mkdir()
    app = create_app(settings=_settings(root), clock=FixedClock(NOW))
    mount_layer1_v3_routes(app, **state)  # type: ignore[arg-type]
    return TestClient(app), root


@pytest.mark.contract
def test_openapi_exposes_cancel_filters_comparison_and_no_invocation() -> None:
    listed = MagicMock()
    listed.execute.return_value = ()
    client, root = _client(list_assets=listed)
    try:
        schema = get_openapi(title="v3", version="3.0", routes=client.app.routes)
        rendered = json.dumps(schema)
        assert "/api/v3/operation-runs/{run_id}/cancellations" in rendered
        assert "requestOperationCancellationV3" in rendered
        assert "compareAssetVersionsV3" in rendered
        assert "lifecycle" in rendered
        assert "tool_risk" in rendered
        assert "invokeTool" not in rendered
        headers = {**layer1_headers(), "Authorization": "Bearer token-test-value"}
        response = client.get(
            "/api/v3/assets",
            headers=headers,
            params={
                "source_id": str(SOURCE_ID),
                "asset_type": "API_OPERATION",
                "lifecycle": "ACTIVE",
                "tool_risk": "READ_ONLY_CANDIDATE",
                "execution_policy": "READ_ONLY_ALLOWED",
            },
        )
    finally:
        shutil.rmtree(root, ignore_errors=True)
    assert response.status_code == 200
    kwargs = listed.execute.call_args.kwargs
    assert kwargs["asset_type"].value == "API_OPERATION"
    assert kwargs["observation_status"].value == "ACTIVE"


@pytest.mark.contract
def test_cancel_and_poll_and_redacted_run_errors() -> None:
    cancel = MagicMock()
    cancel.execute.return_value = CancelOperationResult(_run(), True)
    getter = MagicMock()
    getter.execute.return_value = OperationRunV3.from_domain(_run(failed=True))
    client, root = _client(cancel_operation=cancel, get_operation_run=getter)
    try:
        headers = {**layer1_headers(), "Authorization": "Bearer token-test-value"}
        accepted = client.post(f"/api/v3/operation-runs/{RUN_ID}/cancellations", headers=headers)
        polled = client.get(f"/api/v3/operation-runs/{RUN_ID}", headers=headers)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    assert accepted.status_code == 202
    assert polled.status_code == 200
    payload = polled.json()
    assert payload["error"]["message"] == redact_public_text(
        "upstream password=super-secret token=abcd failed"
    )
    assert "super-secret" not in json.dumps(payload)


@pytest.mark.contract
def test_asset_filters_issues_and_provenance_comparison_surface() -> None:
    summary = AssetSummaryV3.model_validate(
        {
            "asset_id": str(ASSET_ID),
            "source_id": str(SOURCE_ID),
            "external_identity": {
                "identity_kind": "API_OPERATION",
                "method": "GET",
                "path": "/customers/{id}",
            },
            "asset_type": "API_OPERATION",
            "lifecycle": "ACTIVE",
            "current_version": 1,
            "fingerprint": "a" * 64,
            "first_seen_at": NOW.isoformat(),
            "last_observed_at": NOW.isoformat(),
            "last_observed_run_id": str(RUN_ID),
            "consecutive_missing_count": 0,
        }
    )
    listed = MagicMock()
    listed.execute.return_value = (summary,)
    issues = MagicMock()
    issues.execute.return_value = ()
    compare = MagicMock()
    compare.execute.return_value = VersionComparisonV3.model_validate(
        {
            "asset_id": str(ASSET_ID),
            "from_version": 1,
            "to_version": 2,
            "changes": (),
        }
    )
    client, root = _client(
        list_assets=listed, list_asset_issues=issues, compare_asset_versions=compare
    )
    try:
        headers = {**layer1_headers(), "Authorization": "Bearer token-test-value"}
        assets = client.get("/api/v3/assets", headers=headers, params={"source_id": str(SOURCE_ID)})
        listed_issues = client.get(
            "/api/v3/asset-issues",
            headers=headers,
            params={"source_id": str(SOURCE_ID), "run_id": str(RUN_ID)},
        )
        compared = client.get(
            f"/api/v3/assets/{ASSET_ID}/comparisons",
            headers=headers,
            params={"from_version": 1, "to_version": 2},
        )
    finally:
        shutil.rmtree(root, ignore_errors=True)
    assert assets.status_code == 200
    assert listed_issues.status_code == 200
    assert compared.status_code == 200
    issues.execute.assert_called_once()
    assert issues.execute.call_args.kwargs["run_id"] == RUN_ID
    assert compared.json()["from_version"] == 1
