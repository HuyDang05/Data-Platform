from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    EncryptedFileCredentialVault,
)
from data_platform.layer1_integration.m02_connector_adapters.composition import (
    build_connector_catalog_service,
)
from data_platform.layer5_management.m01_management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayService,
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.sources.source_operations import (
    PersistentWaveAManager,
)
from tests.layer5_management.m01_management_gateway.unit.test_beta_connector_management import (
    _catalog,
)

OPERATOR_HEADERS = {
    "X-Organization-ID": "org",
    "X-Principal-ID": "operator",
    "X-Roles": "OPERATOR",
}


def _client() -> TestClient:
    app = FastAPI()
    app.state.management_gateway = GatewayService(build_connector_catalog_service())
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    return TestClient(app)


def test_layer2_run_collection_contract_exposes_bounded_cursor_filters() -> None:
    app = FastAPI()
    app.state.management_gateway = GatewayService(build_connector_catalog_service())
    app.include_router(create_management_router())
    paths = app.openapi()["paths"]

    expected = {
        "/api/management/v1/layer2/runs/{run_id}/steps": {
            "cursor",
            "page_size",
            "module",
            "state",
            "asset_id",
        },
        "/api/management/v1/layer2/runs/{run_id}/assets": {
            "cursor",
            "page_size",
            "state",
            "module",
        },
        "/api/management/v1/layer2/runs/{run_id}/outputs": {
            "cursor",
            "page_size",
            "module",
            "asset_id",
        },
    }
    for path, names in expected.items():
        parameters = paths[path]["get"]["parameters"]
        query_names = {item["name"] for item in parameters if item["in"] == "query"}
        assert query_names == names
        page_size = next(item for item in parameters if item["name"] == "page_size")
        assert page_size["schema"]["maximum"] == 200


def test_catalog_is_real_and_unsupported_command_fails_explicitly() -> None:
    client = _client()
    catalog = client.get("/api/management/v1/connectors")
    assert catalog.status_code == 200
    assert len(catalog.json()["items"]) == 15
    available = [
        item["key"] for item in catalog.json()["items"] if item["runtime_status"] == "AVAILABLE"
    ]
    assert available == ["mongodb"]

    denied = client.post(
        "/api/management/v1/sources",
        headers={**OPERATOR_HEADERS, "Idempotency-Key": "source-1"},
        json={"payload": {}},
    )
    assert denied.status_code == 503
    assert denied.headers["content-type"].startswith("application/problem+json")


def test_uncomposed_operational_queries_fail_closed_with_problem_details() -> None:
    client = _client()

    for path in ("assets", "runs", "candidates", "audit"):
        response = client.get(f"/api/management/v1/{path}", headers={"X-Organization-ID": "org"})
        assert response.status_code == 503
        assert response.headers["content-type"].startswith("application/problem+json")
        assert response.json()["code"] == "MANAGEMENT_DEPENDENCY_UNAVAILABLE"


def test_source_onboarding_exchanges_password_for_opaque_reference() -> None:
    reference_id = uuid4()

    class Reader:
        def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
            assert "credential" not in body
            return {"source_id": str(uuid4()), "credential_ref": body["credential_ref"]}

    class Vault:
        def store_username_password(self, **values: str) -> SimpleNamespace:
            assert values["password"] == "one-time-password"  # noqa: S105
            return SimpleNamespace(
                reference_id=reference_id,
                credential_type="USERNAME_PASSWORD",
                masked_identifier="a**********r",
                created_at=datetime(2026, 10, 23, tzinfo=UTC),
            )

        def revoke(
            self, reference_id: UUID, organization_id: str, *, actor: str, reason: str
        ) -> None:
            raise AssertionError((reference_id, organization_id, actor, reason))

    app = FastAPI()
    app.state.management_gateway = GatewayService(
        build_connector_catalog_service(),
        Reader(),
        Vault(),  # type: ignore[arg-type]
    )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    response = TestClient(app).post(
        "/api/management/v1/sources",
        headers={**OPERATOR_HEADERS, "Idempotency-Key": "atlas-create-1"},
        json={
            "connector_key": "mongodb",
            "source_key": "atlas-sales",
            "display_name": "Atlas Sales",
            "technical_owner_id": "operator",
            "business_owner_id": "data-owner",
            "credential": {
                "username": "atlas-reader",
                "password": "one-time-password",
                "auth_source": "admin",
            },
            "endpoint": {
                "srv_host": "cluster0.example.mongodb.net",
                "database": "sales",
                "tls_mode": "REQUIRED",
            },
            "scope": {"database": "sales", "include_collections": ["orders"]},
        },
    )

    assert response.status_code == 201
    assert response.json()["credential_ref"] == str(reference_id)
    assert "one-time-password" not in response.text
    assert "atlas-reader" not in response.text


def test_source_and_durable_run_routes(tmp_path: Path) -> None:
    app = FastAPI()
    catalog = _catalog()
    app.state.management_gateway = GatewayService(
        catalog,
        PersistentWaveAManager(catalog, tmp_path / "gateway.json"),
        EncryptedFileCredentialVault(tmp_path / "secrets"),
    )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    client = TestClient(app)
    body = {
        "connector_key": "mongodb",
        "source_key": "mongo-api",
        "display_name": "Mongo API",
        "credential": {
            "username": "atlas-reader",
            "password": "synthetic-password",
            "auth_source": "admin",
        },
        "technical_owner_id": "operator",
        "business_owner_id": "data-owner",
        "endpoint": {"value": "mongo.internal"},
        "scope": {"path": "sales"},
    }
    created = client.post(
        "/api/management/v1/sources",
        headers={**OPERATOR_HEADERS, "Idempotency-Key": "create-1"},
        json=body,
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
    source_list_item = client.get("/api/management/v1/sources", headers=headers).json()["items"][0]
    assert "assets" not in source_list_item
    assert "activity" not in source_list_item
    assert "configuration" not in source_list_item
    assert "configuration_versions" not in source_list_item
    assert (
        client.get(f"/api/management/v1/sources/{source_id}", headers=OPERATOR_HEADERS).status_code
        == 200
    )
    accepted = client.post(
        f"/api/management/v1/sources/{source_id}/actions/discover",
        headers={**OPERATOR_HEADERS, "Idempotency-Key": "discover-1"},
    )
    assert accepted.status_code == 202 and accepted.headers["retry-after"] == "1"
    run_id = accepted.json()["run_id"]
    assert (
        client.get(f"/api/management/v1/runs/{run_id}", headers=OPERATOR_HEADERS).json()["state"]
        == "RUNNING"
    )
    assert (
        client.get(f"/api/management/v1/runs/{run_id}", headers=OPERATOR_HEADERS).json()["state"]
        == "SUCCEEDED"
    )
    retry = client.post(f"/api/management/v1/runs/{run_id}/actions/retry", headers=OPERATOR_HEADERS)
    assert retry.status_code == 202 and retry.json()["run_id"] != run_id


def test_source_routes_reject_missing_keys_and_invalid_actions(tmp_path: Path) -> None:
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
        headers={**OPERATOR_HEADERS, "Idempotency-Key": "x"},
    )
    assert response.status_code == 422


def test_viewer_cannot_issue_operator_commands(tmp_path: Path) -> None:
    app = FastAPI()
    catalog = _catalog()
    app.state.management_gateway = GatewayService(
        catalog, PersistentWaveAManager(catalog, tmp_path / "rbac.json")
    )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    client = TestClient(app)
    response = client.post(
        "/api/management/v1/sources",
        headers={
            "X-Organization-ID": "org",
            "X-Principal-ID": "viewer",
            "X-Roles": "VIEWER",
            "Idempotency-Key": "viewer-create",
        },
        json={"connector_key": "mongodb"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "MANAGEMENT_FORBIDDEN"


def test_review_publish_handoff_routes_and_role_gate(tmp_path: Path) -> None:
    app = FastAPI()
    catalog = _catalog()
    manager = PersistentWaveAManager(catalog, tmp_path / "publication.json")
    app.state.management_gateway = GatewayService(catalog, manager)
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    client = TestClient(app)
    source = manager.create_source(
        {
            "connector_key": "s3-compatible",
            "source_key": "handoff-api",
            "display_name": "Handoff API",
            "credential_ref": "vault://wave-a/handoff-api",
            "technical_owner_id": "operator",
            "business_owner_id": "data-owner",
            "endpoint": {"value": "s3.internal"},
            "scope": {"path": "docs/report.pdf"},
            "organization_id": "org",
        }
    )
    for kind in ("validate", "discover"):
        run = manager.request_run(source["source_id"], kind)
        manager.run(run["run_id"])
        manager.run(run["run_id"])
    candidate = client.get("/api/management/v1/candidates", headers=OPERATOR_HEADERS).json()[
        "items"
    ][0]
    assert "assets" not in candidate
    forbidden = client.post(
        f"/api/management/v1/candidates/{candidate['candidate_id']}/actions/approve",
        headers={"X-Organization-ID": "org", "X-Principal-ID": "viewer", "X-Roles": "VIEWER"},
        json={"reason": "not authorized", "expected_version": 0},
    )
    assert forbidden.status_code == 403
    actor = {"X-Organization-ID": "org", "X-Principal-ID": "steward", "X-Roles": "DATA_STEWARD"}
    approved = client.post(
        f"/api/management/v1/candidates/{candidate['candidate_id']}/actions/approve",
        headers=actor,
        json={"reason": "evidence accepted", "expected_version": 0},
    )
    assert approved.status_code == 200
    published = client.post(
        f"/api/management/v1/candidates/{candidate['candidate_id']}/actions/publish",
        headers={**actor, "Idempotency-Key": "publish-api"},
        json={"reason": "release", "expected_version": 0},
    )
    assert published.status_code == 200
    manifest_id = published.json()["manifest_id"]
    assert (
        client.get(
            f"/api/management/v1/manifests/{manifest_id}/handoff", headers=OPERATOR_HEADERS
        ).status_code
        == 200
    )
    assert client.get(
        f"/api/management/v1/sources/{source['source_id']}/manifests", headers=OPERATOR_HEADERS
    ).json()["items"]
    assert client.get("/api/management/v1/assets", headers=OPERATOR_HEADERS).json()["items"]
    assert client.get("/api/management/v1/runs", headers=OPERATOR_HEADERS).json()["items"]
    assert client.get("/api/management/v1/audit", headers=OPERATOR_HEADERS).json()["items"]
