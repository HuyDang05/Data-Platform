from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer1.connector_adapters.composition import build_connector_catalog_service
from data_platform.layer5.management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5.management_gateway.application import GatewayService, GatewayUnavailable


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
