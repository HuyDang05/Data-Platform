"""E2E AC-013: cross-tenant status is concealed; owner sees QUEUED without secrets."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.v1.run import (
    FORBIDDEN_RUN_STATUS_FIELDS,
    ProcessingRunStatusView,
)
from integration.layer2.memory_store import MemoryIntakeStore
from integration.layer2.status_http import (
    CROSS_ACTOR,
    ingest_valid_run,
    status_client,
    status_headers,
)
from unit.layer2.conftest_f008 import CORRELATION


@pytest.mark.e2e
def test_ac013_cross_tenant_status_is_not_found() -> None:
    store = MemoryIntakeStore()
    run_id = ingest_valid_run(store)
    client = status_client(store)
    owner = client.get(f"/api/v1/layer2/runs/{run_id}", headers=status_headers())
    assert owner.status_code == 200
    view = ProcessingRunStatusView.model_validate(owner.json())
    assert view.correlation_id == CORRELATION
    assert view.status.value == "QUEUED"
    for name in FORBIDDEN_RUN_STATUS_FIELDS:
        assert name not in owner.json()

    concealed = client.get(
        f"/api/v1/layer2/runs/{run_id}",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    assert concealed.status_code == 404
    body = concealed.json()
    assert body["code"] == "NOT_FOUND"
    assert str(run_id) not in str(body)
    assert "local-demo" not in body.get("message", "")
