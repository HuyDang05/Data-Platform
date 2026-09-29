"""Cross-tenant GET status and quality-report concealment (404)."""

from __future__ import annotations

import pytest

from data_platform.layer2.application.use_cases.get_quality_report import GetQualityReport
from data_platform.layer2.application.use_cases.get_run import GetRun
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.errors import PlatformError
from integration.layer2.status_http import CROSS_ACTOR, status_client, status_headers
from unit.layer2.conftest_f008 import CORRELATION, TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


def _context(tenant_id: str = TENANT) -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=tenant_id,
        actor_id="engineer-hr",
        correlation_id=CORRELATION,
    )


@pytest.mark.integration
def test_owner_can_read_status_and_quality_after_structured_processing() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    status = GetRun(store).execute(run_id, _context())
    quality = GetQualityReport(store).execute(run_id, _context())
    assert status.tenant_id == TENANT
    assert status.correlation_id == CORRELATION
    assert quality.run_id == run_id
    assert quality.correlation_id == CORRELATION
    assert quality.quarantined_count == 1


@pytest.mark.integration
def test_wrong_tenant_status_and_quality_are_not_found() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    with pytest.raises(PlatformError) as status_error:
        GetRun(store).execute(run_id, _context(tenant_id="other-demo"))
    with pytest.raises(PlatformError) as quality_error:
        GetQualityReport(store).execute(run_id, _context(tenant_id="other-demo"))
    assert status_error.value.code == "NOT_FOUND"
    assert quality_error.value.code == "NOT_FOUND"
    assert status_error.value.message == "Resource not found"
    assert str(run_id) not in status_error.value.message


@pytest.mark.integration
def test_http_cross_tenant_actor_conceals_status_and_quality() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    client = status_client(store)
    status = client.get(
        f"/api/v1/layer2/runs/{run_id}",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    quality = client.get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    assert status.status_code == 404
    assert quality.status_code == 404
    assert status.json()["code"] == "NOT_FOUND"
    assert quality.json()["code"] == "NOT_FOUND"
    assert str(run_id) not in str(status.json())
    assert str(run_id) not in str(quality.json())
    assert "PASS_WITH_WARNINGS" not in str(quality.json())


@pytest.mark.integration
def test_http_foreign_tenant_header_conceals_quality() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    response = status_client(store).get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(tenant_id="other-demo", actor_id=CROSS_ACTOR),
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
