from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer5.management_gateway import api


class Layer2Stub:
    def overview(self, organization_id: str) -> dict[str, Any]:
        return {"organization_id": organization_id, "runtime": {"L2-M01": "AVAILABLE"}}

    def runs(
        self, organization_id: str, *, cursor: str | None, limit: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        return ([{"run_id": "run-1", "organization_id": organization_id}], None)

    def process_manifest(self, organization_id: str, manifest_id: str) -> dict[str, Any]:
        return {"organization_id": organization_id, "manifest_id": manifest_id, "state": "QUEUED"}

    def control(
        self, organization_id: str, run_id: str, action: str, actor_id: str
    ) -> dict[str, Any]:
        return {"run_id": run_id, "action": action, "actor_id": actor_id}


def _client() -> TestClient:
    app = FastAPI()
    app.dependency_overrides[api._layer2_service] = lambda: Layer2Stub()
    app.add_exception_handler(api.GatewayUnavailable, api.gateway_error_response)  # type: ignore[arg-type]
    app.include_router(api.create_management_router())
    return TestClient(app)


def test_layer2_read_namespace_is_tenant_scoped_and_distinct() -> None:
    client = _client()
    overview = client.get(
        "/api/management/v1/layer2/overview", headers={"X-Organization-ID": "org-a"}
    )
    runs = client.get(
        "/api/management/v1/layer2/runs", headers={"X-Organization-ID": "org-a"}
    )

    assert overview.status_code == 200
    assert overview.json()["organization_id"] == "org-a"
    assert runs.status_code == 200
    assert runs.json()["items"][0]["organization_id"] == "org-a"


def test_layer2_process_and_control_require_operator_headers() -> None:
    client = _client()
    denied = client.post(
        "/api/management/v1/layer2/manifests/manifest-1/actions/process",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "viewer",
            "X-Roles": "VIEWER",
            "Idempotency-Key": "process-1",
        },
    )
    accepted = client.post(
        "/api/management/v1/layer2/manifests/manifest-1/actions/process",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "operator",
            "X-Roles": "OPERATOR",
            "Idempotency-Key": "process-1",
        },
    )

    assert denied.status_code == 403
    assert accepted.status_code == 202
    assert accepted.json()["state"] == "QUEUED"
