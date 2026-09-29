"""E2E F009-AC-021-023: inspect status/quality without PII or operational row payloads."""

from __future__ import annotations

from json import dumps

import pytest

from data_platform.layer2.contracts.v1.quality_report import QualityReportSummaryView
from data_platform.layer2.contracts.v1.run import (
    FORBIDDEN_RUN_STATUS_FIELDS,
    ProcessingRunStatusView,
)
from integration.layer2.memory_store import MemoryIntakeStore
from integration.layer2.status_http import CROSS_ACTOR, status_client, status_headers
from unit.layer2.conftest_f008 import CORRELATION, TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store

GOLD_PII_MARKERS = (
    "clean@example.com",
    "Clean Customer",
    "nguyen.a@example.com",
    "not-an-email",
)


def _operational_dump(store: MemoryIntakeStore) -> str:
    return dumps(
        {
            "runs": list(store.runs.values()),
            "snapshots": list(store.snapshots.values()),
            "steps": store.steps,
            "outbox": store.outbox,
            "extracted_batches": store.extracted_batches,
            "checkpoints": list(store.checkpoints.values()),
            "artifacts": store.artifacts,
            "quality_reports": store.quality_reports,
            "outbox_events": store.outbox_events,
            "attempts": store.attempts,
            "access_attempts": store.access_attempts,
        },
        default=str,
    )


@pytest.mark.e2e
def test_ac021_cross_tenant_status_and_quality_are_not_found() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    client = status_client(store)
    owner_status = client.get(f"/api/v1/layer2/runs/{run_id}", headers=status_headers())
    owner_quality = client.get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(),
    )
    assert owner_status.status_code == 200
    assert owner_quality.status_code == 200
    view = ProcessingRunStatusView.model_validate(owner_status.json())
    quality = QualityReportSummaryView.model_validate(owner_quality.json())
    assert view.correlation_id == CORRELATION
    assert quality.correlation_id == CORRELATION

    concealed_status = client.get(
        f"/api/v1/layer2/runs/{run_id}",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    concealed_quality = client.get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(actor_id=CROSS_ACTOR),
    )
    assert concealed_status.status_code == 404
    assert concealed_quality.status_code == 404
    assert str(run_id) not in concealed_status.text
    assert str(run_id) not in concealed_quality.text
    assert "local-demo" not in concealed_status.json().get("message", "")


@pytest.mark.e2e
def test_ac022_api_and_task_omit_secrets_and_raw_pii() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    client = status_client(store)
    status = client.get(f"/api/v1/layer2/runs/{run_id}", headers=status_headers())
    quality = client.get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(),
    )
    body = status.json()
    for name in FORBIDDEN_RUN_STATUS_FIELDS:
        assert name not in body
    combined = status.text + quality.text
    for marker in GOLD_PII_MARKERS:
        assert marker not in combined
    assert "password" not in combined
    assert store.outbox[0]["payload"].get("password") is None


@pytest.mark.e2e
def test_ac023_operational_rows_are_manifests_not_full_payloads() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    dumped = _operational_dump(store)
    for marker in GOLD_PII_MARKERS:
        assert marker not in dumped
    for artifact in store.artifacts:
        assert "uri" in artifact
        assert "checksum_sha256" in artifact
        assert "payload" not in artifact
        assert "rows" not in artifact
    for batch in store.extracted_batches:
        assert "content_checksum" in batch
        assert "record_count" in batch
        assert "rows" not in batch
        assert "records" not in batch
    report = store.quality_reports[0]
    assert "accepted_count" in report
    assert "issue_counts_by_rule" in report
    assert "records" not in report
