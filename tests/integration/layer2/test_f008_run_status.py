"""Cross-tenant GET concealment and owner status for QUEUED/BLOCKED runs."""

from __future__ import annotations

from uuid import UUID

import pytest

from data_platform.layer2.application.use_cases.get_run import GetRun
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.contracts.v1.run import FORBIDDEN_RUN_STATUS_FIELDS
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from data_platform.shared.kernel.errors import PlatformError
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from integration.layer2.status_http import (
    CROSS_ACTOR,
    ingest_valid_run,
    status_client,
    status_headers,
)
from unit.layer2.conftest_f008 import (
    CORRELATION,
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


def _context(tenant_id: str = TENANT) -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=tenant_id,
        actor_id="engineer-hr",
        correlation_id=CORRELATION,
    )


@pytest.mark.integration
def test_owner_get_returns_queued_status_with_correlation() -> None:
    store = MemoryIntakeStore()
    run_id = ingest_valid_run(store)
    view = GetRun(store).execute(run_id, _context())
    assert view.status is ProcessingRunStatus.QUEUED
    assert view.correlation_id == CORRELATION
    assert view.tenant_id == TENANT
    assert FORBIDDEN_RUN_STATUS_FIELDS.isdisjoint(view.model_dump())


@pytest.mark.integration
def test_get_run_wrong_tenant_is_not_found() -> None:
    store = MemoryIntakeStore()
    run_id = ingest_valid_run(store)
    with pytest.raises(PlatformError) as error:
        GetRun(store).execute(run_id, _context(tenant_id="other-demo"))
    assert error.value.code == "NOT_FOUND"
    assert error.value.message == "Resource not found"


@pytest.mark.integration
def test_http_cross_tenant_actor_is_concealed_without_leaking_run() -> None:
    store = MemoryIntakeStore()
    run_id = ingest_valid_run(store)
    response = status_client(store).get(
        f"/api/v1/layer2/runs/{run_id}",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "NOT_FOUND"
    assert str(run_id) not in str(body)
    assert "QUEUED" not in str(body)


@pytest.mark.integration
def test_http_foreign_tenant_header_is_concealed() -> None:
    store = MemoryIntakeStore()
    run_id = ingest_valid_run(store)
    response = status_client(store).get(
        f"/api/v1/layer2/runs/{run_id}",
        headers=status_headers(tenant_id="other-demo", actor_id=CROSS_ACTOR),
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.integration
def test_blocked_run_status_is_visible_to_owner() -> None:
    store = MemoryIntakeStore()
    event = valid_published_event()
    event["tenant_id"] = "other-tenant"
    with pytest.raises(Layer2Error) as error:
        IngestPublishedAsset(
            store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
        ).execute(event)
    assert error.value.code == Layer2ErrorCode.L2_TENANT_MISMATCH
    run_id = UUID(str(next(iter(store.runs.values()))["run_id"]))
    view = GetRun(store).execute(run_id, _context(tenant_id="other-tenant"))
    assert view.status is ProcessingRunStatus.BLOCKED
    assert view.error_code == Layer2ErrorCode.L2_TENANT_MISMATCH
    assert view.correlation_id == CORRELATION
