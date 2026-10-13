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
    assert response.status_code == 202
    assert response.headers["location"].startswith("/api/v1/validation-runs/")
