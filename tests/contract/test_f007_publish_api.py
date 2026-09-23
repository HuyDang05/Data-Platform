"""v7 publish 202/422 and GET publication status."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer1.api.v7.router import mount_layer1_v7_routes
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublicationResult
from data_platform.layer1.contracts.v7.publication import PublicationRef, PublicationStatusView
from data_platform.layer1.domain.publication import create_publication
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 23, 8, 0, tzinfo=UTC)
ASSET_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
PUBLICATION_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "f007-contract"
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
            "compose_project": "data-platform-f007-publish-contract",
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


def _publication() -> object:
    return create_publication(
        tenant_id="synthetic-tenant",
        asset_id=ASSET_ID,
        asset_version=1,
        mapping_version="catalog-mapping-f007-v1",
        projection_fingerprint="a" * 64,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        idempotency_key="f007-publish-0001",
        actor_id="steward-hr",
        created_at=NOW,
        publication_id=PUBLICATION_ID,
    )


def _client(enqueue: MagicMock, getter: MagicMock) -> TestClient:
    app = create_app(settings=_settings(), clock=FixedClock(NOW))
    mount_layer1_v7_routes(app, enqueue_publication=enqueue, get_publication=getter)
    return TestClient(app)


def _headers(idempotency_key: str = "f007-publish-0001") -> dict[str, str]:
    return {
        **layer1_headers(idempotency_key=idempotency_key),
        "Authorization": "Bearer token-test-value",
        "X-Actor-ID": "steward-hr",
    }


@pytest.mark.contract
def test_publish_returns_202_and_get_status() -> None:
    publication = _publication()
    enqueue = MagicMock()
    enqueue.execute.return_value = EnqueuePublicationResult(
        publication=publication, created=True, dispatch_confirmed=True
    )
    getter = MagicMock()
    succeeded = replace(
        publication.transition(PublicationStatus.PUBLISHING, now=NOW).transition(
            PublicationStatus.SUCCEEDED, now=NOW
        ),
        catalog_ref="local-demo.source.public.tbl_24",
    )
    getter.execute.return_value = succeeded
    client = _client(enqueue, getter)
    created = client.post(
        f"/api/v7/assets/{ASSET_ID}:publish",
        headers=_headers(),
        json={"schema_version": "7.0", "asset_version": 1},
    )
    assert created.status_code == 202
    body = created.json()
    PublicationRef.model_validate(body)
    assert body["publication_id"] == str(PUBLICATION_ID)
    assert body["status"] == "PENDING"
    status_response = client.get(f"/api/v7/publications/{PUBLICATION_ID}", headers=_headers())
    assert status_response.status_code == 200
    view = PublicationStatusView.model_validate(status_response.json())
    assert view.catalog_ref is not None


@pytest.mark.contract
def test_publish_without_asset_version_returns_422() -> None:
    client = _client(MagicMock(), MagicMock())
    response = client.post(
        f"/api/v7/assets/{ASSET_ID}:publish",
        headers=_headers(),
        json={"schema_version": "7.0"},
    )
    assert response.status_code == 422
