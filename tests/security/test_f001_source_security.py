"""US1 secret rejection and source tenant-concealment tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.application.use_cases.register_source import SourceRegistration
from data_platform.layer1.contracts.sources import SourceDetail
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers, source_registration

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    root = tmp_path / "secrets"
    root.mkdir()
    files: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        path = root / name
        path.write_text(f"{name}-test-value", encoding="utf-8")
        files[name] = path
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "test",
            "environment_id": "f001-test",
            "tenant_id": "synthetic-tenant",
            "compose_project": "data-platform-f001-security",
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
            "secret_root": root,
            "operational_password_file": files["operational"],
            "crm_password_file": files["crm"],
            "dev_token_file": files["token"],
            "broker_url": "redis://redis:6379/0",
        }
    )


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock]:
    register = MagicMock()
    register.execute.return_value = cast(SourceRegistration, MagicMock())
    list_sources = MagicMock()
    list_sources.execute.return_value = ()
    get_source = MagicMock()
    get_source.execute.return_value = cast(SourceDetail, MagicMock())
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_source_registry_routes(
        app,
        register_source=register,
        list_sources=list_sources,
        get_source=get_source,
    )
    return TestClient(app), register, get_source


def _headers(*, tenant_id: str = "synthetic-tenant") -> dict[str, str]:
    headers = layer1_headers(tenant_id=tenant_id)
    headers["Authorization"] = "Bearer token-test-value"
    return headers


@pytest.mark.security
def test_nested_plaintext_secret_is_rejected_without_invoking_registration(tmp_path: Path) -> None:
    client, register, _ = _client(tmp_path)
    body = source_registration()
    configuration = cast(dict[str, object], body["configuration"])
    configuration["password"] = "phase3-plaintext-canary"  # noqa: S105

    response = client.post("/api/v1/sources", headers=_headers(), json=body)

    assert response.status_code == 422
    assert "phase3-plaintext-canary" not in response.text
    register.execute.assert_not_called()


@pytest.mark.security
def test_cross_tenant_source_lookup_is_concealed_before_query(tmp_path: Path) -> None:
    client, _, get_source = _client(tmp_path)

    response = client.get(
        f"/api/v1/sources/{SOURCE_ID}", headers=_headers(tenant_id="alternate-tenant")
    )

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    assert str(SOURCE_ID) not in response.text
    get_source.execute.assert_not_called()
