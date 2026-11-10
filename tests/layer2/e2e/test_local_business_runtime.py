from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from data_platform.demo.local_business import LocalBusinessRuntime, create_local_business_app


def _client(database: Path) -> TestClient:
    return TestClient(create_local_business_app(LocalBusinessRuntime(database)))


def test_three_business_journeys_and_negative_gate_are_public_and_idempotent(
    tmp_path: Path,
) -> None:
    database = tmp_path / "local-business.db"
    with _client(database) as client:
        automatic = client.post(
            "/api/management/v1/layer2/local-business/journeys/automatic",
            headers={"Idempotency-Key": "journey-automatic"},
        )
        assert automatic.status_code == 200
        assert automatic.json()["state"] == "SUCCEEDED"
        assert automatic.json()["manifest_id"]
        manifest = client.get(
            f"/api/management/v2/layer2/manifests/{automatic.json()['manifest_id']}",
            params={"organization_id": "local-demo"},
            headers={"Authorization": "Bearer local-business-token"},
        ).json()
        reconciled = client.post(
            f"/api/management/v2/layer2/publication-intents/{manifest['logical_id']}/reconcile",
            headers={
                "Authorization": "Bearer local-business-token",
                "Idempotency-Key": "reconcile-automatic",
            },
            json={"organization_id": "local-demo", "active_generation": 1, "cancelled": False},
        )
        assert reconciled.json()["receipt_count"] == 1

        duplicate = client.post(
            "/api/management/v1/layer2/local-business/journeys/automatic",
            headers={"Idempotency-Key": "journey-automatic"},
        )
        assert duplicate.json()["run_id"] == automatic.json()["run_id"]

        document = client.post(
            "/api/management/v1/layer2/local-business/journeys/document",
            headers={"Idempotency-Key": "journey-document"},
        ).json()
        assert document["state"] == "SUCCEEDED"
        chunks = client.get(
            "/api/management/v1/layer2/chunks", params={"run_id": document["run_id"]}
        ).json()["items"]
        assert chunks
        assert chunks[0]["embedding"]["execution_kind"] == "LOCAL_DETERMINISTIC"
        assert chunks[0]["embedding"]["dimension"] == 8
        assert "vector" not in chunks[0]["embedding"]

        review = client.post(
            "/api/management/v1/layer2/local-business/journeys/review",
            headers={"Idempotency-Key": "journey-review"},
        ).json()
        assert review["state"] == "WAITING_REVIEW"
        task = client.get(
            "/api/management/v2/layer2/review-tasks",
            params={"organization_id": "local-demo"},
            headers={"Authorization": "Bearer local-business-token"},
        ).json()["items"][0]
        claimed = client.post(
            f"/api/management/v2/layer2/review-tasks/{task['task_id']}/claim",
            headers={"Authorization": "Bearer local-business-token"},
            json={
                "organization_id": "local-demo",
                "expected_task_version": task["version"],
                "lease_id": "lease-local-review",
            },
        ).json()
        decision = client.post(
            f"/api/management/v2/layer2/review-tasks/{task['task_id']}/decisions",
            headers={
                "Authorization": "Bearer local-business-token",
                "Idempotency-Key": "decision-review-approve",
            },
            json={
                "organization_id": "local-demo",
                "expected_task_version": claimed["version"],
                "lease_id": "lease-local-review",
                "decision": "APPROVE",
                "reason_code": "LOCAL_REVIEW_APPROVED",
            },
        ).json()
        assert decision["effect_state"] == "APPLIED"
        assert (
            client.get(f"/api/management/v1/layer2/runs/{review['run_id']}").json()["state"]
            == "SUCCEEDED"
        )

        rejected = client.post(
            "/api/management/v1/layer2/local-business/journeys/negative",
            headers={"Idempotency-Key": "journey-negative"},
        ).json()
        assert rejected["state"] == "FAILED"
        assert rejected["manifest_id"] is None


def test_restart_resumes_review_and_preserves_public_receipts(tmp_path: Path) -> None:
    database = tmp_path / "restart.db"
    with _client(database) as client:
        waiting = client.post(
            "/api/management/v1/layer2/local-business/journeys/review",
            headers={"Idempotency-Key": "restart-review"},
        ).json()
    with _client(database) as restarted:
        run = restarted.get(f"/api/management/v1/layer2/runs/{waiting['run_id']}").json()
        assert run["state"] == "WAITING_REVIEW"
        capabilities = restarted.get("/api/management/v1/layer2/capabilities").json()["modules"]
        for module in ("L2-M06", "L2-M07", "L2-M08"):
            assert capabilities[module]["configured"] is True
            assert capabilities[module]["worker_ready"] is True
            assert capabilities[module]["execution_kind"] == "LOCAL_DETERMINISTIC"
