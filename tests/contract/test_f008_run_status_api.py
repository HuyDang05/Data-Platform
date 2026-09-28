"""GET /api/v1/layer2/runs/{run_id} 200/404 envelopes for F008 US5."""

from __future__ import annotations

from uuid import uuid4

import pytest
import yaml
from scripts.verify_contracts import F008_REVIEWED_OPENAPI

from data_platform.layer2.contracts.v1.run import (
    FORBIDDEN_RUN_STATUS_FIELDS,
    ProcessingRunStatusView,
)
from data_platform.shared.contracts.errors import ErrorEnvelope
from integration.layer2.memory_store import MemoryIntakeStore
from integration.layer2.status_http import (
    CROSS_ACTOR,
    ingest_valid_run,
    status_client,
    status_headers,
)


@pytest.mark.contract
def test_openapi_get_run_200_and_404_envelopes() -> None:
    document = yaml.safe_load(F008_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    spec = document["paths"]["/api/v1/layer2/runs/{run_id}"]["get"]
    assert spec["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ProcessingRunStatus"
    }
    assert spec["responses"]["404"] == {"$ref": "#/components/responses/Error"}
    status_schema = document["components"]["schemas"]["ProcessingRunStatus"]
    properties = status_schema["properties"]
    assert FORBIDDEN_RUN_STATUS_FIELDS.isdisjoint(properties)
    assert "additionalProperties" in status_schema
    assert status_schema["additionalProperties"] is False


@pytest.mark.contract
def test_get_run_200_matches_status_view_without_secrets() -> None:
    store = MemoryIntakeStore()
    run_id = ingest_valid_run(store)
    response = status_client(store).get(
        f"/api/v1/layer2/runs/{run_id}", headers=status_headers()
    )
    assert response.status_code == 200
    body = response.json()
    view = ProcessingRunStatusView.model_validate(body)
    assert view.run_id == run_id
    assert view.status.value == "QUEUED"
    assert FORBIDDEN_RUN_STATUS_FIELDS.isdisjoint(body)


@pytest.mark.contract
def test_get_run_404_uses_stable_not_found_envelope() -> None:
    store = MemoryIntakeStore()
    ingest_valid_run(store)
    response = status_client(store).get(
        f"/api/v1/layer2/runs/{uuid4()}", headers=status_headers()
    )
    assert response.status_code == 404
    envelope = ErrorEnvelope.model_validate(response.json())
    assert envelope.code == "NOT_FOUND"
    assert envelope.message == "Resource not found"
    assert "QUEUED" not in envelope.message
    client = status_client(store)
    concealed = client.get(
        f"/api/v1/layer2/runs/{uuid4()}",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    assert concealed.status_code == 404
    assert ErrorEnvelope.model_validate(concealed.json()).code == "NOT_FOUND"
