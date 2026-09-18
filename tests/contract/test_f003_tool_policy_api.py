"""F003/US3 v3 tool policy contract fields and asset filters."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.openapi.utils import get_openapi
from fastapi.testclient import TestClient
from pydantic import ValidationError

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v3.router import mount_layer1_v3_routes
from data_platform.layer1.contracts.v3.assets import McpToolMetadataV3
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")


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
            "compose_project": "data-platform-f003-tool-policy-contract",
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


def _tool_metadata(
    *,
    tool_risk: str,
    execution_policy: str,
) -> McpToolMetadataV3:
    return McpToolMetadataV3.model_validate(
        {
            "metadata_kind": "MCP_TOOL",
            "identity": {"identity_kind": "MCP_TOOL", "canonical_name": "search_customer"},
            "tool_risk": tool_risk,
            "execution_policy": execution_policy,
            "provenance": {"policy_version": "f003-demo-v1"},
            "policy_version": "f003-demo-v1",
            "policy_reasons": ["READ_ONLY_ELIGIBLE"],
        }
    )


@pytest.mark.contract
def test_allowed_and_rejected_tool_policy_combinations() -> None:
    assert (
        _tool_metadata(
            tool_risk="READ_ONLY_CANDIDATE", execution_policy="READ_ONLY_ALLOWED"
        ).tool_risk
        == "READ_ONLY_CANDIDATE"
    )
    assert (
        _tool_metadata(
            tool_risk="SIDE_EFFECTING", execution_policy="HUMAN_APPROVAL_REQUIRED"
        ).execution_policy
        == "HUMAN_APPROVAL_REQUIRED"
    )
    assert (
        _tool_metadata(
            tool_risk="SIDE_EFFECTING", execution_policy="DENY_AUTO_INVOKE"
        ).execution_policy
        == "DENY_AUTO_INVOKE"
    )
    assert (
        _tool_metadata(tool_risk="UNKNOWN", execution_policy="DENY_AUTO_INVOKE").tool_risk
        == "UNKNOWN"
    )
    with pytest.raises(ValidationError):
        _tool_metadata(tool_risk="READ_ONLY_CANDIDATE", execution_policy="DENY_AUTO_INVOKE")
    with pytest.raises(ValidationError):
        _tool_metadata(tool_risk="UNKNOWN", execution_policy="READ_ONLY_ALLOWED")


@pytest.mark.contract
def test_v3_list_assets_exposes_tool_policy_filters_without_invocation() -> None:
    listed = MagicMock()
    listed.execute.return_value = ()
    root = Path(".pytest-tmp-f003-tool-policy")
    if root.exists():
        shutil.rmtree(root)
    root.mkdir()
    try:
        app = create_app(settings=_settings(root), clock=FixedClock(NOW))
        mount_layer1_v3_routes(app, list_assets=listed)
        client = TestClient(app)

        response = client.get(
            "/api/v3/assets",
            headers={**layer1_headers(), "Authorization": "Bearer token-test-value"},
            params={
                "source_id": str(SOURCE_ID),
                "asset_type": "MCP_TOOL",
                "tool_risk": "READ_ONLY_CANDIDATE",
                "execution_policy": "READ_ONLY_ALLOWED",
            },
        )
    finally:
        shutil.rmtree(root, ignore_errors=True)

    assert response.status_code == 200
    listed.execute.assert_called_once()
    kwargs = listed.execute.call_args.kwargs
    assert kwargs["source_id"] == SOURCE_ID
    assert kwargs["asset_type"].value == "MCP_TOOL"
    assert kwargs["tool_risk"].value == "READ_ONLY_CANDIDATE"
    assert kwargs["execution_policy"].value == "READ_ONLY_ALLOWED"
    schema = get_openapi(title="v3", version="3.0", routes=app.routes)
    rendered = json.dumps(schema)
    assert "tool_risk" in rendered
    assert "execution_policy" in rendered
    assert "invokeTool" not in rendered
    assert "tools/call" not in rendered
