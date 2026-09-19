"""Cross-tenant F004 index/retrieve/get-package concealment."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v4.router import mount_layer1_v4_routes
from data_platform.layer1.application.ports.embedding_index import DisabledEmbeddingIndex
from data_platform.layer1.application.use_cases.retrieve_context import (
    GetContextPackage,
    RetrieveContext,
)
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v4.context import RetrieveContextRequest
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import ALTERNATE_TENANT_ID, layer1_headers
from integration.layer1.test_f004_indexing import NOW
from integration.layer1.test_f004_retrieval import _Repo, _RetrieveUnit, _table, _Version

ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
RUN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
PACKAGE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")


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
            "compose_project": "data-platform-f004-tenant",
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


def _headers(tenant_id: str) -> dict[str, str]:
    headers = layer1_headers(tenant_id=tenant_id, idempotency_key="f004-tenant-0001")
    headers["Authorization"] = "Bearer token-test-value"
    return headers


def _client(tmp_path: Path) -> tuple[TestClient, dict[str, MagicMock]]:
    mocks = {
        "start": MagicMock(),
        "get_run": MagicMock(),
        "get_state": MagicMock(),
        "retrieve": MagicMock(),
        "get_package": MagicMock(),
    }
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v4_routes(
        app,
        start_index_document=mocks["start"],
        get_index_run=mocks["get_run"],
        get_document_index_state=mocks["get_state"],
        retrieve_context=mocks["retrieve"],
        get_context_package=mocks["get_package"],
    )
    return TestClient(app), mocks


@pytest.mark.security
def test_cross_tenant_v4_surfaces_do_not_execute_use_cases(tmp_path: Path) -> None:
    client, mocks = _client(tmp_path)
    foreign = _headers(ALTERNATE_TENANT_ID)
    gets = (
        client.get(f"/api/v4/index-runs/{RUN_ID}", headers=foreign),
        client.get(f"/api/v4/documents/{ASSET_ID}/index-state", headers=foreign),
        client.get(f"/api/v4/context-packages/{PACKAGE_ID}", headers=foreign),
    )
    assert all(response.status_code == 404 for response in gets)
    assert all(response.json()["code"] == "NOT_FOUND" for response in gets)
    index = client.post(
        f"/api/v4/documents/{ASSET_ID}/index",
        headers=foreign,
        json={"schema_version": "4.0", "document_asset_version": 1},
    )
    retrieve = client.post(
        "/api/v4/context/retrieve",
        headers=foreign,
        json={
            "schema_version": "4.0",
            "target_asset_id": str(ASSET_ID),
            "target_asset_version": 1,
        },
    )
    assert index.status_code == 403
    assert retrieve.status_code == 403
    assert index.json()["code"] == "ACCESS_DENIED"
    assert retrieve.json()["code"] == "ACCESS_DENIED"
    assert "tenant-b" not in index.text.casefold()
    assert "exists" not in retrieve.json().get("message", "").casefold()
    for mock in mocks.values():
        mock.execute.assert_not_called()


@pytest.mark.security
def test_retrieve_and_get_package_conceal_foreign_tenant_catalog_rows() -> None:
    table, metadata = _table("tbl_24", "public", "ERP_DB", "ma_nv")
    unit = _RetrieveUnit({table.id: table}, {table.id: (_Version(1, metadata),)})
    retrieve = RetrieveContext(_Repo(unit), DisabledEmbeddingIndex(), FixedClock(NOW))
    foreign = AccessContext("f001-test", ALTERNATE_TENANT_ID, "local-developer", uuid4())
    with pytest.raises(ResourceNotFoundError, match="Target asset not found"):
        retrieve.execute(
            RetrieveContextRequest(
                target_asset_id=table.id,
                target_asset_version=1,
                query="ma_nv",
            ),
            context=foreign,
        )
    getter = GetContextPackage(_Repo(unit))
    with pytest.raises(ResourceNotFoundError, match="Context package not found"):
        getter.execute(PACKAGE_ID, foreign)
