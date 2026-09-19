"""v4 retrieve/get-package HTTP; classification fields stay off the wire."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v4.router import mount_layer1_v4_routes
from data_platform.layer1.contracts.v4.context import ContextPackage, RetrievalScores
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 19, 8, tzinfo=UTC)
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PACKAGE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
RETRIEVAL_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")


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
            "compose_project": "data-platform-f004-retrieve-contract",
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


def _package() -> ContextPackage:
    return ContextPackage(
        context_package_id=PACKAGE_ID,
        retrieval_id=RETRIEVAL_ID,
        tenant_id="synthetic-tenant",
        target_asset_id=ASSET_ID,
        target_asset_version=1,
        query_fingerprint="a" * 64,
        original_terms=("ma_nv",),
        derived_terms=("ERP_DB.public.tbl_24",),
        expanded_terms=({"term": "ma_nv", "origin": "USER"},),
        retrieval_policy_version="retrieval-policy-f004-v1",
        retrieval_method="LEXICAL_ONLY",
        result_status="SUCCEEDED",
        evidence=(),
        scores=RetrievalScores(fused=0.9, lexical=0.9, semantic=None),
        access_filtered_count=0,
        warnings=("SEMANTIC_INDEX_UNAVAILABLE",),
        created_at=NOW,
    )


def _client(tmp_path: Path) -> tuple[TestClient, MagicMock, MagicMock]:
    retrieve = MagicMock()
    retrieve.execute.return_value = _package()
    get_package = MagicMock()
    get_package.execute.return_value = _package()
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v4_routes(
        app,
        retrieve_context=retrieve,
        get_context_package=get_package,
    )
    return TestClient(app), retrieve, get_package


def _headers() -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key="f004-retrieve-0001"),
        "Authorization": "Bearer token-test-value",
    }


@pytest.mark.contract
def test_v4_retrieve_and_get_package_omit_classification(tmp_path: Path) -> None:
    client, retrieve, get_package = _client(tmp_path)
    accepted = client.post(
        "/api/v4/context/retrieve",
        headers=_headers(),
        json={
            "schema_version": "4.0",
            "target_asset_id": str(ASSET_ID),
            "target_asset_version": 1,
            "query": "ma_nv",
        },
    )
    assert accepted.status_code == 200
    body = accepted.json()
    assert body["retrieval_method"] == "LEXICAL_ONLY"
    assert "classification" not in body
    assert "proposed_domain" not in body
    polled = client.get(f"/api/v4/context-packages/{PACKAGE_ID}", headers=_headers())
    assert polled.status_code == 200
    assert polled.json()["context_package_id"] == str(PACKAGE_ID)
    retrieve.execute.assert_called_once()
    get_package.execute.assert_called_once()
    dumped = ContextPackage.model_validate(body).model_dump()
    assert "classification" not in dumped
