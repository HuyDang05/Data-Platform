from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer5_management.m01_management_gateway import api


class Layer2Stub:
    include_history = False

    def platform_health(self, organization_id: str) -> dict[str, Any]:
        return {
            "organization_id": organization_id,
            "environment_profile": "checkpoint",
            "layer3_handoff_status": "BLOCKED_INCOMPLETE_LAYER2",
        }

    def publication_artifacts(self, organization_id: str, *, limit: int) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "catalog_id": "catalog-1"}][:limit]

    def reconcile_publication(
        self,
        organization_id: str,
        *,
        dry_run: bool,
        limit: int,
        actor_id: str,
        idempotency_key: str,
    ) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "code": "ORPHAN_OBJECT"}][:limit]

    def create_publication_backup(
        self, organization_id: str, *, actor_id: str, idempotency_key: str
    ) -> dict[str, Any]:
        return {"organization_id": organization_id, "backup_id": "backup-1"}

    def run_restore_drill(
        self,
        organization_id: str,
        backup_id: str,
        *,
        actor_id: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        return {"organization_id": organization_id, "backup_id": backup_id, "state": "VERIFIED"}

    def normalization_policies(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "identity": "MAPPING:customer:1.0"}]

    def normalization_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "assignment_id": "assignment-1"}]

    def normalization_baselines(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "baseline_id": "baseline-1"}]

    def normalization_observations(
        self, organization_id: str, **filters: Any
    ) -> tuple[list[dict[str, Any]], str | None]:
        return (
            [
                {
                    "organization_id": organization_id,
                    "observation_id": "observation-1",
                    **filters,
                }
            ],
            "next-page" if filters.get("limit") == 1 else None,
        )

    def normalization_duplicate_groups(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "group_id": "group-1"}]

    def resolution_policies(self, organization_id: str) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "policy_id": "resolution-1"}]

    def entity_resolution_readiness(self, organization_id: str) -> dict[str, Any]:
        return {
            "items": [
                {
                    "run_id": "run-1",
                    "source_id": "source-1",
                    "m04_total": 1,
                    "m04_succeeded": 1,
                    "ready": True,
                }
            ],
            "minimum_sources": 2,
            "ready_sources": 1,
            "organization_id": organization_id,
        }

    def entity_resolution_progress(self, organization_id: str) -> dict[str, Any]:
        return {
            "organization_id": organization_id,
            "state": "RUNNING",
            "percent": 50.0,
            "steps": {"steps": 2, "succeeded": 1, "running": 1, "queued": 0, "failed": 0},
            "runs": [],
        }

    def start_entity_resolution(
        self, organization_id: str, run_ids: tuple[str, ...]
    ) -> dict[str, Any]:
        return {
            "organization_id": organization_id,
            "cohort_id": "cohort-1",
            "run_ids": list(run_ids),
            "outcome": "STARTED",
        }

    def resolution_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        return []

    def resolution_promotions(self, organization_id: str) -> list[dict[str, Any]]:
        return []

    def resolution_collection(
        self, organization_id: str, collection: str, *, limit: int
    ) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "collection": collection}][:limit]

    def evaluate_resolution_policy(
        self, organization_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        return {"organization_id": organization_id, "promotion_decision": "REVIEW_ONLY"}

    def assign_normalization_policy(self, organization_id: str, assignment: dict[str, str]) -> str:
        return f"{organization_id}:{assignment['source_id']}"

    def decide_normalization_baseline(
        self, organization_id: str, baseline_id: str, action: str
    ) -> None:
        return None

    def overview(self, organization_id: str) -> dict[str, Any]:
        return {"organization_id": organization_id, "runtime": {"L2-M01": "AVAILABLE"}}

    def semantic_artifacts(self, organization_id: str, *, limit: int) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "semantic_id": "semantic-1"}][:limit]

    def chunk_artifacts(self, organization_id: str, *, limit: int) -> list[dict[str, Any]]:
        return [{"organization_id": organization_id, "chunk_id": "chunk-1"}][:limit]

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

    def delete_process(self, organization_id: str, run_id: str, actor_id: str) -> dict[str, Any]:
        return {
            "root_run_id": run_id,
            "deleted_attempts": 3,
            "deleted_normalization_observations": 2,
            "state": "DELETED",
            "deleted_by": actor_id,
        }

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

    def entity_versions(self, organization_id: str, entity_id: str) -> list[dict[str, Any]]:
        return [
            {
                "organization_id": organization_id,
                "entity_id": entity_id,
                "snapshot_version": 1,
            }
        ]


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
    runs = client.get("/api/management/v1/layer2/runs", headers={"X-Organization-ID": "org-a"})

    assert overview.status_code == 200
    assert overview.json()["organization_id"] == "org-a"
    assert runs.status_code == 200
    assert runs.json()["items"][0]["organization_id"] == "org-a"


def test_optional_m06_m07_collections_are_real_routes_not_unavailable_fallbacks() -> None:
    client = _client()
    headers = {"X-Organization-ID": "org-a"}

    semantics = client.get("/api/management/v1/layer2/semantics", headers=headers)
    chunks = client.get("/api/management/v1/layer2/chunks", headers=headers)

    assert semantics.status_code == 200
    assert semantics.json()["items"][0]["semantic_id"] == "semantic-1"
    assert chunks.status_code == 200
    assert chunks.json()["items"][0]["chunk_id"] == "chunk-1"


def test_platform_health_and_safe_operations_require_confirmation_and_idempotency() -> None:
    client = _client()
    viewer = {"X-Organization-ID": "org-a"}
    operator = {
        **viewer,
        "X-Principal-ID": "operator",
        "X-Roles": "OPERATOR",
        "Idempotency-Key": "wave4-operation-1",
    }
    assert (
        client.get("/api/management/v1/layer2/platform-health", headers=viewer).json()[
            "layer3_handoff_status"
        ]
        == "BLOCKED_INCOMPLETE_LAYER2"
    )
    assert (
        client.get("/api/management/v1/layer2/artifacts", headers=viewer).json()["items"][0][
            "catalog_id"
        ]
        == "catalog-1"
    )

    rejected = client.post(
        "/api/management/v1/layer2/operations/reconciliation",
        headers=operator,
        json={"dry_run": False},
    )
    dry_run = client.post(
        "/api/management/v1/layer2/operations/reconciliation",
        headers=operator,
        json={"dry_run": True},
    )
    backup = client.post(
        "/api/management/v1/layer2/operations/backups",
        headers=operator,
        json={"confirm": True},
    )
    restore = client.post(
        "/api/management/v1/layer2/operations/backups/backup-1/restore-drill",
        headers=operator,
        json={"confirm": True},
    )
    assert rejected.status_code == 422
    assert dry_run.status_code == 202 and dry_run.json()["anomaly_count"] == 1
    assert backup.status_code == 201 and backup.json()["backup_id"] == "backup-1"
    assert restore.status_code == 202 and restore.json()["state"] == "VERIFIED"


def test_normalization_policy_assignment_and_baseline_api_is_tenant_scoped() -> None:
    client = _client()
    headers = {"X-Organization-ID": "org-a"}
    policies = client.get("/api/management/v1/layer2/normalization/policies", headers=headers)
    assignments = client.get("/api/management/v1/layer2/normalization/assignments", headers=headers)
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


def test_normalization_observations_accept_cursor_paging_and_lineage_filters() -> None:
    response = _client().get(
        "/api/management/v1/layer2/normalization/observations",
        headers={"X-Organization-ID": "org-a"},
        params={
            "page_size": 1,
            "cursor": "opaque",
            "run_id": "run-1",
            "source_id": "source-1",
            "asset_id": "asset-1",
            "severity": "WARNING",
        },
    )

    assert response.status_code == 200
    assert response.json()["next_cursor"] == "next-page"
    assert response.json()["items"][0] == {
        "organization_id": "org-a",
        "observation_id": "observation-1",
        "cursor": "opaque",
        "limit": 1,
        "run_id": "run-1",
        "source_id": "source-1",
        "asset_id": "asset-1",
        "severity": "WARNING",
    }


def test_entity_resolution_cohort_start_requires_operator_and_idempotency() -> None:
    client = _client()
    readiness = client.get(
        "/api/management/v1/layer2/entity-resolution/readiness",
        headers={"X-Organization-ID": "org-a"},
    )
    denied = client.post(
        "/api/management/v1/layer2/entity-resolution/actions/start",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "viewer",
            "X-Roles": "VIEWER",
            "Idempotency-Key": "cohort-1",
        },
        json={"run_ids": ["run-1", "run-2"]},
    )
    accepted = client.post(
        "/api/management/v1/layer2/entity-resolution/actions/start",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "operator",
            "X-Roles": "OPERATOR",
            "Idempotency-Key": "cohort-1",
        },
        json={"run_ids": ["run-1", "run-2"]},
    )

    assert readiness.status_code == 200
    assert readiness.json()["items"][0]["ready"] is True
    assert denied.status_code == 403
    assert accepted.status_code == 202
    assert accepted.json()["cohort_id"] == "cohort-1"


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

    restarted = client.post(
        "/api/management/v1/layer2/runs/run-1/actions/restart",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "operator",
            "X-Roles": "OPERATOR",
        },
    )
    assert restarted.status_code == 202
    assert restarted.json()["action"] == "restart"

    delete_denied = client.delete(
        "/api/management/v1/layer2/runs/run-1",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "viewer",
            "X-Roles": "VIEWER",
        },
    )
    deleted = client.delete(
        "/api/management/v1/layer2/runs/run-1",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "operator",
            "X-Roles": "OPERATOR",
        },
    )
    assert delete_denied.status_code == 403
    assert deleted.status_code == 200
    assert deleted.json()["state"] == "DELETED"
    assert deleted.json()["deleted_attempts"] == 3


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


def test_layer2_entity_versions_are_tenant_scoped() -> None:
    response = _client().get(
        "/api/management/v1/layer2/entities/entity-1/versions",
        headers={"X-Organization-ID": "org-a"},
    )

    assert response.status_code == 200
    assert response.json()["items"] == [
        {
            "organization_id": "org-a",
            "entity_id": "entity-1",
            "snapshot_version": 1,
        }
    ]


def test_entity_resolution_api_is_tenant_scoped_and_evaluation_requires_operator() -> None:
    client = _client()
    policies = client.get(
        "/api/management/v1/layer2/entity-resolution/policies",
        headers={"X-Organization-ID": "org-a"},
    )
    denied = client.post(
        "/api/management/v1/layer2/entity-resolution/evaluations",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "viewer",
            "X-Roles": "VIEWER",
        },
        json={},
    )
    accepted = client.post(
        "/api/management/v1/layer2/entity-resolution/evaluations",
        headers={
            "X-Organization-ID": "org-a",
            "X-Principal-ID": "operator",
            "X-Roles": "OPERATOR",
        },
        json={},
    )

    assert policies.json()["items"][0]["organization_id"] == "org-a"
    assert denied.status_code == 403
    assert accepted.status_code == 201
    assert accepted.json()["promotion_decision"] == "REVIEW_ONLY"


def test_entity_resolution_progress_is_readable_by_viewers() -> None:
    response = _client().get(
        "/api/management/v1/layer2/entity-resolution/progress",
        headers={"X-Organization-ID": "org-a"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["organization_id"] == "org-a"
    assert body["state"] == "RUNNING"
    assert body["steps"]["succeeded"] == 1
