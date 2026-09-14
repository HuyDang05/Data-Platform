"""US6 asset and version tenant-concealment security tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
ASSET_ID = UUID("44444444-4444-4444-8444-444444444444")


class _Secret:
    def get_secret_value(self) -> str:
        return "local-test-token"


class _Settings:
    environment_id = "f001-test"
    tenant_id = "synthetic-tenant"

    def development_token(self) -> _Secret:
        return _Secret()


def _client() -> tuple[TestClient, MagicMock, MagicMock, MagicMock]:
    list_assets = MagicMock()
    get_asset = MagicMock()
    get_asset.execute.side_effect = ResourceNotFoundError("Asset not found")
    list_versions = MagicMock()
    list_versions.execute.side_effect = ResourceNotFoundError("Asset not found")
    app = create_app(settings=cast(Any, _Settings()), clock=FixedClock(NOW))
    mount_source_registry_routes(
        app,
        register_source=MagicMock(),
        list_sources=MagicMock(),
        get_source=MagicMock(),
        list_assets=list_assets,
        get_asset=get_asset,
        list_asset_versions=list_versions,
    )
    return TestClient(app), list_assets, get_asset, list_versions


@pytest.mark.security
def test_cross_tenant_asset_surfaces_are_concealed_before_query_execution() -> None:
    client, list_assets, get_asset, list_versions = _client()
    headers = layer1_headers(tenant_id="alternate-tenant")

    responses = (
        client.get("/api/v1/assets", headers=headers),
        client.get(f"/api/v1/assets/{ASSET_ID}", headers=headers),
        client.get(f"/api/v1/assets/{ASSET_ID}/versions", headers=headers),
    )

    assert all(response.status_code == 404 for response in responses)
    assert all(response.json()["code"] == "NOT_FOUND" for response in responses)
    list_assets.execute.assert_not_called()
    get_asset.execute.assert_not_called()
    list_versions.execute.assert_not_called()


@pytest.mark.security
def test_unknown_asset_and_foreign_version_history_share_not_found_shape() -> None:
    client, _, get_asset, list_versions = _client()
    headers = layer1_headers()

    detail = client.get(f"/api/v1/assets/{ASSET_ID}", headers=headers)
    history = client.get(f"/api/v1/assets/{ASSET_ID}/versions", headers=headers)

    assert detail.status_code == history.status_code == 404
    assert detail.json()["code"] == history.json()["code"] == "NOT_FOUND"
    assert "tenant" not in detail.text.lower()
    assert "tenant" not in history.text.lower()
    get_asset.execute.assert_called_once()
    list_versions.execute.assert_called_once()
