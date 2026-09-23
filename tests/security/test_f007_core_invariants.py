"""Tenant FQN isolation, GET concealment, and zero secrets in F007 payloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v7.router import mount_layer1_v7_routes
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.domain.catalog_projection import catalog_fqn
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import ALTERNATE_TENANT_ID, layer1_headers
from integration.layer1.test_f005_rule_only import NOW, SOURCE_ID, TENANT
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)

PUBLICATION_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
_FORBIDDEN = ("password", "api_key", "token", "secret", "credential", "bearer")


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[1] / "artifacts" / "f007-security"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _settings() -> EnvironmentConfiguration:
    secret_root = _scratch() / "secrets"
    secret_root.mkdir(exist_ok=True)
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
            "compose_project": "data-platform-f007-security",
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


def _client(*, getter: MagicMock) -> TestClient:
    app = create_app(settings=cast(Any, _settings()), clock=FixedClock(NOW))
    mount_layer1_v7_routes(app, get_publication=getter)
    return TestClient(app)


@pytest.mark.security
def test_catalog_fqn_is_tenant_scoped_and_not_shared() -> None:
    left = catalog_fqn(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        schema_name="public",
        object_name="tbl_24",
    )
    right = catalog_fqn(
        tenant_id="tenant-b",
        source_id=SOURCE_ID,
        schema_name="public",
        object_name="tbl_24",
    )
    assert left.startswith("tenant-a.")
    assert right.startswith("tenant-b.")
    assert left != right
    catalog = FakeCatalog()
    catalog.upsert(
        tenant_id="tenant-a",
        catalog_fqn=left,
        catalog_kind="TABLE",
        body={"object_name": "tbl_24"},
        etag=None,
    )
    assert catalog.get_by_fqn("tenant-b", left) is None
    assert catalog.get_by_fqn("tenant-b", right) is None
    assert catalog.get_by_fqn("tenant-a", left) is not None


@pytest.mark.security
def test_cross_tenant_publication_get_is_concealed_before_query() -> None:
    getter = MagicMock()
    client = _client(getter=getter)
    headers = {
        **layer1_headers(tenant_id=ALTERNATE_TENANT_ID),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": "steward-hr",
    }
    response = client.get(f"/api/v7/publications/{PUBLICATION_ID}", headers=headers)
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    assert "catalog_ref" not in response.json()
    getter.execute.assert_not_called()


@pytest.mark.security
def test_projection_plan_and_outbox_omit_secrets() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    result = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-sec-a-0001",
        context=_context(),
    )
    ExecutePublication(repo, catalog, mapping, policy, clock).execute(TENANT, result.publication.id)
    dumped = json.dumps(
        {
            "outbox": unit.outbox,
            "plans": [
                {
                    "catalog_ref": dict(plan.catalog_ref or {}),
                    "raw_reference": plan.raw_reference,
                    "processors": list(plan.recommended_processors),
                }
                for plan in unit.plans.values()
            ],
            "projections": [getattr(item, "body", item) for item in unit.projections],
        },
        default=str,
    ).lower()
    assert all(token not in dumped for token in _FORBIDDEN)
    assert any(item.get("event_type") == "layer1.asset.published" for item in unit.outbox)
