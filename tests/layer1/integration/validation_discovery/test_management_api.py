from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from data_platform.layer1.validation_discovery.composition import build_module_local_app


@pytest.mark.integration
def test_module_local_api_matches_fourteen_operation_contract() -> None:
    app = build_module_local_app()
    document = app.openapi()
    operations = {
        value["operationId"]
        for path in document["paths"].values()
        for method, value in path.items()
        if method in {"get", "post", "put", "patch", "delete"}
    }
    assert len(operations) == 14
    assert "requestValidation" in operations
    response = TestClient(app).post(
        "/api/v1/sources/00000000-0000-0000-0000-000000000001/"
        "config-versions/00000000-0000-0000-0000-000000000002/validation-runs",
        headers={"Idempotency-Key": "key"},
    )
    assert response.status_code == 503


class _Workflow:
    validation_run_id = UUID("10000000-0000-0000-0000-000000000001")

    def request_validation(
        self, source_id: UUID, config_version_id: UUID, idempotency_key: str
    ) -> UUID:
        assert source_id == UUID("00000000-0000-0000-0000-000000000001")
        assert config_version_id == UUID("00000000-0000-0000-0000-000000000002")
        assert idempotency_key == "key"
        return self.validation_run_id

    def get_validation(self, run_id: UUID) -> dict[str, object]:
        assert run_id == self.validation_run_id
        return {"validation_run_id": str(run_id), "status": "SUCCEEDED", "steps": []}


@pytest.mark.integration
def test_validation_routes_delegate_to_the_composed_workflow() -> None:
    workflow = _Workflow()
    client = TestClient(build_module_local_app(workflow=workflow))

    accepted = client.post(
        "/api/v1/sources/00000000-0000-0000-0000-000000000001/"
        "config-versions/00000000-0000-0000-0000-000000000002/validation-runs",
        headers={"Idempotency-Key": "key"},
    )
    assert accepted.status_code == 202
    assert accepted.json() == {"run_id": str(workflow.validation_run_id), "status": "QUEUED"}
    assert accepted.headers["location"].endswith(str(workflow.validation_run_id))

    loaded = client.get(f"/api/v1/validation-runs/{workflow.validation_run_id}")
    assert loaded.status_code == 200
    assert loaded.json()["status"] == "SUCCEEDED"
