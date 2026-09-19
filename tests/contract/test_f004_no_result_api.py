"""v4 retrieve contract: NO_RESULT packages have empty evidence and no generated text."""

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
from data_platform.layer1.contracts.v4.context import ContextPackage
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 19, 8, tzinfo=UTC)
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PACKAGE_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
RETRIEVAL_ID = UUID("99999999-9999-4999-8999-999999999999")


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
            "compose_project": "data-platform-f004-no-result-contract",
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
        original_terms=("warehouse_temperature_quantum_code",),
        derived_terms=("tbl_24",),
        expanded_terms=(
            {"term": "warehouse_temperature_quantum_code", "origin": "USER"},
        ),
        retrieval_policy_version="retrieval-policy-f004-v1",
        retrieval_method="LEXICAL_ONLY",
        result_status="NO_RESULT",
        evidence=(),
        scores=None,
        access_filtered_count=0,
        warnings=("SEMANTIC_INDEX_UNAVAILABLE",),
        created_at=NOW,
    )


@pytest.mark.contract
def test_no_result_package_has_empty_evidence(tmp_path: Path) -> None:
    retrieve = MagicMock()
    retrieve.execute.return_value = _package()
    app = create_app(settings=_settings(tmp_path), clock=FixedClock(NOW))
    mount_layer1_v4_routes(app, retrieve_context=retrieve)
    client = TestClient(app)
    headers = {
        **layer1_headers(idempotency_key="f004-no-result-0001"),
        "Authorization": "Bearer token-test-value",
    }
    response = client.post(
        "/api/v4/context/retrieve",
        headers=headers,
        json={
            "schema_version": "4.0",
            "target_asset_id": str(ASSET_ID),
            "target_asset_version": 1,
            "query": "warehouse_temperature_quantum_code",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["result_status"] == "NO_RESULT"
    assert body["evidence"] == []
    rendered = str(body).casefold()
    assert "therefore" not in rendered
    assert "in summary" not in rendered
    assert "classification" not in body
    ContextPackage.model_validate(body)
