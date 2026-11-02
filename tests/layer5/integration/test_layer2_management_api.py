from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer5.management_gateway import api


class Layer2Stub:
    include_history = False

    def normalization_policies(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "identity": "MAPPING:customer:1.0"}]

    def normalization_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "assignment_id": "assignment-1"}]

    def normalization_baselines(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "baseline_id": "baseline-1"}]

    def normalization_observations(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "observation_id": "observation-1"}]

    def normalization_duplicate_groups(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "group_id": "group-1"}]

    def assign_normalization_policy(
        self, organization_id: str, assignment: dict[str, str]
    ) -> str:
        return f"{organization_id}:{assignment['source_id']}"

    def decide_normalization_baseline(
        self, organization_id: str, baseline_id: str, action: str
    ) -> None:
        return None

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

    def entities(
        self, organization_id: str, *, limit: int, include_history: bool
    ) -> list[dict[str, Any]]:
        self.include_history = include_history
        return [
            {
                "projection_kind": "M05_BATCH",
                "organization_id": organization_id,
                "artifact_id": "batch-1",
                "decision_summary": None,
            }
        ][:limit]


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


def test_normalization_policy_assignment_and_baseline_api_is_tenant_scoped() -> None:
    client = _client()
    headers = {"X-Organization-ID": "org-a"}
    policies = client.get("/api/management/v1/layer2/normalization/policies", headers=headers)
    assignments = client.get(
        "/api/management/v1/layer2/normalization/assignments", headers=headers
    )
    baselines = client.get(
        "/api/management/v1/layer2/normalization/schema-baselines", headers=headers
    )
    observations = client.get(
        "/api/management/v1/layer2/normalization/observations", headers=headers
    )
    duplicates = client.get(
        "/api/management/v1/layer2/normalization/duplicate-groups", headers=headers
    )
    assert policies.json()["items"][0]["organization_id"] == "org-a"
    assert assignments.json()["items"][0]["organization_id"] == "org-a"
    assert baselines.json()["items"][0]["organization_id"] == "org-a"
    assert observations.json()["items"][0]["organization_id"] == "org-a"
    assert duplicates.json()["items"][0]["organization_id"] == "org-a"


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


def test_layer2_entities_are_bounded_and_history_is_explicit() -> None:
    client = _client()
    response = client.get(
        "/api/management/v1/layer2/entities?include_history=true&page_size=10",
        headers={"X-Organization-ID": "org-a"},
    )
    rejected = client.get(
        "/api/management/v1/layer2/entities?page_size=201",
        headers={"X-Organization-ID": "org-a"},
    )

    assert response.status_code == 200
    assert response.json()["items"] == [
        {
            "projection_kind": "M05_BATCH",
            "organization_id": "org-a",
            "artifact_id": "batch-1",
            "decision_summary": None,
        }
    ]
    assert rejected.status_code == 422
