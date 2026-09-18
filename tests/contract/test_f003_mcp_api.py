"""F003/US2 v3 MCP source API contract."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.openapi.utils import get_openapi
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v3.router import mount_layer1_v3_routes
from data_platform.layer1.application.use_cases.register_source import SourceRegistrationV2
from data_platform.layer1.contracts.v3.sources import SourceCreate, SourceDetailV3
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityKind,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    ConfigurationKind,
    McpSourceConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")
REGISTRATION = json.loads(
    Path("infra/fixtures/mcp/source-registration.json").read_text(encoding="utf-8")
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
            "compose_project": "data-platform-f003-mcp-contract",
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


@pytest.mark.contract
def test_v3_register_mcp_source_returns_stdio_detail_without_secrets(tmp_path: Path) -> None:
    configuration = McpSourceConfiguration(
        configuration_kind=ConfigurationKind.MCP_TRUSTED_STDIO,
        profile="2025-11-25",
        endpoint=None,
        server_definition_ref="fixture://f003/mcp/customer-server-v1",
        credential_ref=None,
        max_pages=100,
        max_items=10_000,
        max_response_bytes=5_242_880,
        policy_version="f003-demo-v1",
    ).to_protocol(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        created_by="tester",
        created_at=NOW,
    )
    scope = CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        scope_kind=ScopeKind.MCP_CAPABILITY,
        rules=(
            CapabilityScopeRule(
                effect=ScopeEffect.ALLOW,
                capability_kinds=(
                    CapabilityKind.RESOURCE,
                    CapabilityKind.RESOURCE_TEMPLATE,
                    CapabilityKind.TOOL,
                ),
                identity_pattern="*",
            ),
        ),
        created_by="tester",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="customer-capabilities-demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.MCP,
    )
    register = MagicMock()
    register.execute.return_value = SourceRegistrationV2(source, configuration, scope)
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v3_routes(app, register_source=register)
    client = TestClient(app)

    created = client.post(
        "/api/v3/sources",
        headers={**layer1_headers(), "Authorization": "Bearer token-test-value"},
        json=REGISTRATION,
    )

    assert created.status_code == 201
    detail = SourceDetailV3.model_validate(created.json())
    assert detail.source.source_type == "MCP"
    assert detail.configuration.configuration_kind == "MCP_TRUSTED_STDIO"
    assert SourceCreate.model_validate(REGISTRATION).root.source_type == "MCP"
    schema = get_openapi(title="v3", version="3.0", routes=app.routes)
    rendered = json.dumps(schema)
    assert "tools/call" not in rendered
    assert "resources/read" not in rendered
    assert "invokeTool" not in rendered
    assert "prompts/get" not in rendered
