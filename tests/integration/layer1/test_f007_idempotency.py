"""Replay HTTP publish and duplicate Celery catalog_publish delivery."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v7.router import mount_layer1_v7_routes
from data_platform.layer1.application.use_cases.enqueue_publication import (
    EnqueuePublication,
    EnqueuePublicationResult,
)
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.domain.publication import create_publication
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.layer1.workers.catalog_publish_task import CatalogPublishTaskHandler
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers
from integration.layer1.test_f005_rule_only import NOW, TENANT
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)

ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PUBLICATION_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
HTTP_NOW = datetime(2026, 9, 23, 8, 0, tzinfo=UTC)


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "f007-idempotency"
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
            "compose_project": "data-platform-f007-idempotency",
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


def _headers() -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key="f007-idem-http-0001"),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": "steward-hr",
    }


@pytest.mark.integration
def test_http_replay_returns_200_same_publication_id() -> None:
    publication = create_publication(
        tenant_id="synthetic-tenant",
        asset_id=ASSET_ID,
        asset_version=1,
        mapping_version="catalog-mapping-f007-v1",
        projection_fingerprint="a" * 64,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f007-idem-http-0001",
        actor_id="steward-hr",
        created_at=HTTP_NOW,
        publication_id=PUBLICATION_ID,
    )
    enqueue = MagicMock()
    enqueue.execute.side_effect = [
        EnqueuePublicationResult(publication=publication, created=True, dispatch_confirmed=True),
        EnqueuePublicationResult(publication=publication, created=False, dispatch_confirmed=True),
    ]
    app = create_app(settings=_settings(), clock=FixedClock(HTTP_NOW))
    mount_layer1_v7_routes(app, enqueue_publication=enqueue, get_publication=MagicMock())
    client = TestClient(app)
    body = {"schema_version": "7.0", "asset_version": 1}
    created = client.post(f"/api/v7/assets/{ASSET_ID}:publish", headers=_headers(), json=body)
    replay = client.post(f"/api/v7/assets/{ASSET_ID}:publish", headers=_headers(), json=body)
    assert created.status_code == 202
    assert replay.status_code == 200
    assert created.json()["publication_id"] == replay.json()["publication_id"]
    assert replay.json()["publication_id"] == str(PUBLICATION_ID)


@pytest.mark.integration
def test_duplicate_celery_delivery_keeps_one_table() -> None:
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
        idempotency_key="f007-idem-worker-0001",
        context=_context(),
    )
    message = CatalogPublicationTaskV7(
        publication_id=result.publication.id,
        tenant_id=TENANT,
        asset_id=asset_id,
        asset_version=1,
        environment_id="f001-test",
        correlation_id=result.publication.correlation_id,
        idempotency_key="f007-idem-worker-0001",
        published_at=NOW,
    )
    handler = Layer1OperationTaskHandler(
        repo,
        type("Credentials", (), {})(),
        type("Connectors", (), {})(),
        clock,
        catalog_publish_executor=CatalogPublishTaskHandler(
            ExecutePublication(repo, catalog, mapping, policy, clock)
        ),
    )
    payload = message.model_dump(mode="json")
    first = handler.execute(payload, execution_token=result.publication.id)
    second = handler.execute(payload, execution_token=result.publication.id)
    assert first.status == "succeeded"
    assert second.status == "succeeded"
    assert catalog.created_count == 1
    assert catalog.entity_count() == 1
    assert unit.publications[result.publication.id].status is PublicationStatus.SUCCEEDED
    assert len(unit.publications) == 1
