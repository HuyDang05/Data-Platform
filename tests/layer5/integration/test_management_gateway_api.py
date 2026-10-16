from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer1.connector_adapters.composition import build_connector_catalog_service
from data_platform.layer5.management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5.management_gateway.application import GatewayService, GatewayUnavailable
from data_platform.layer5.management_gateway.wave_a import PersistentWaveAManager
from tests.layer5.unit.test_wave_a_management import _catalog


def _client() -> TestClient:
    app = FastAPI()
    app.state.management_gateway = GatewayService(build_connector_catalog_service())
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    return TestClient(app)


def test_catalog_is_real_and_unsupported_command_fails_explicitly() -> None:
    client = _client()
    catalog = client.get("/api/management/v1/connectors")
    assert catalog.status_code == 200
    assert len(catalog.json()["items"]) == 15
    assert not any(item["runtime_status"] == "AVAILABLE" for item in catalog.json()["items"])

    denied = client.post(
        "/api/management/v1/sources",
        headers={"Idempotency-Key": "source-1"},
        json={"payload": {}},
    )
    assert denied.status_code == 503
    assert denied.headers["content-type"].startswith("application/problem+json")


def test_wave_a_source_and_durable_run_routes(tmp_path: Path) -> None:
    app = FastAPI()
    catalog = _catalog()
    app.state.management_gateway = GatewayService(
        catalog, PersistentWaveAManager(catalog, tmp_path / "gateway.json")
    )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    client = TestClient(app)
    body = {
        "connector_key": "mongodb",
        "source_key": "mongo-api",
        "display_name": "Mongo API",
        "credential_ref": "vault://wave-a/mongo-api",
        "technical_owner_id": "operator",
        "endpoint": {"value": "mongo.internal"},
        "scope": {"path": "sales"},
    }
    created = client.post(
        "/api/management/v1/sources", headers={"Idempotency-Key": "create-1"}, json=body
    )
    assert created.status_code == 201 and created.headers["location"].endswith(
        created.json()["source_id"]
    )
    source_id = created.json()["source_id"]
    headers = {
        "X-Organization-ID": "org",
        "X-Principal-ID": "operator",
        "X-Roles": "PLATFORM_ADMIN",
    }
    assert client.get("/api/management/v1/sources", headers=headers).json()["items"]
    assert client.get(f"/api/management/v1/sources/{source_id}").status_code == 200
    accepted = client.post(
        f"/api/management/v1/sources/{source_id}/actions/discover",
        headers={"Idempotency-Key": "discover-1"},
    )
    assert accepted.status_code == 202 and accepted.headers["retry-after"] == "1"
    run_id = accepted.json()["run_id"]
    assert client.get(f"/api/management/v1/runs/{run_id}").json()["state"] == "RUNNING"
    assert client.get(f"/api/management/v1/runs/{run_id}").json()["state"] == "SUCCEEDED"
    retry = client.post(f"/api/management/v1/runs/{run_id}/actions/retry")
    assert retry.status_code == 202 and retry.json()["run_id"] != run_id


def test_wave_a_routes_reject_missing_keys_and_invalid_actions(tmp_path: Path) -> None:
    app = FastAPI()
    catalog = _catalog()
    app.state.management_gateway = GatewayService(
        catalog, PersistentWaveAManager(catalog, tmp_path / "guard.json")
    )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    client = TestClient(app)
    assert client.post("/api/management/v1/sources", json={}).status_code == 422
    response = client.post(
        "/api/management/v1/sources/missing/actions/publish",
        headers={"Idempotency-Key": "x"},
    )
    assert response.status_code == 422
