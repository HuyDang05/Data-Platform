"""F003/US1 v3 REST source API contract."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v3.router import mount_layer1_v3_routes
from data_platform.layer1.application.use_cases.register_source import SourceRegistrationV2
from data_platform.layer1.contracts.v3.sources import SourceCreate, SourceDetailV3
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    OpenApiSourceConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers
from unittest.mock import MagicMock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
REGISTRATION = json.loads(
    Path("infra/fixtures/openapi/source-registration.json").read_text(encoding="utf-8")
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
            "compose_project": "data-platform-f003-contract",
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
def test_v3_register_rest_source_returns_openapi_detail_without_secrets(tmp_path: Path) -> None:
    configuration = OpenApiSourceConfiguration(
        profile="3.1.1",
        document_reference_kind="MANAGED_OBJECT",
        document_reference="fixture://f003/openapi/v1/openapi.yaml",
        service_base_url_override=None,
        credential_ref=None,
        allowed_origins=("https://fixtures.data-platform.local",),
        allow_relative=True,
        max_document_bytes=5_242_880,
        max_total_bytes=26_214_400,
        max_documents=20,
        max_reference_depth=32,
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
        scope_kind=ScopeKind.API_OPERATION,
        rules=(
            CapabilityScopeRule(effect=ScopeEffect.ALLOW, path_pattern="/**"),
            CapabilityScopeRule(effect=ScopeEffect.DENY, path_pattern="/admin/**"),
        ),
        created_by="tester",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="returns-api-demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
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
    payload = created.json()
    detail = SourceDetailV3.model_validate(payload)
    assert detail.source.source_type == "REST_API"
    assert "password" not in created.text
    assert SourceCreate.model_validate(REGISTRATION).root.source_type == "REST_API"
