"""GET run status optional F009 fields and quality-report summary contracts."""

from __future__ import annotations

from uuid import uuid4

import pytest
import yaml
from scripts.verify_contracts import F009_REVIEWED_OPENAPI

from data_platform.layer2.contracts.v1.quality_report import (
    FORBIDDEN_QUALITY_SUMMARY_FIELDS,
    QualityReportSummaryView,
)
from data_platform.layer2.contracts.v1.run import (
    FORBIDDEN_RUN_STATUS_FIELDS,
    ProcessingRunStatusView,
)
from data_platform.shared.contracts.errors import ErrorEnvelope
from integration.layer2.status_http import (
    ingest_valid_run,
    status_client,
    status_headers,
)
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.contract
def test_openapi_quality_report_and_status_optional_fields() -> None:
    document = yaml.safe_load(F009_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    status_path = document["paths"]["/api/v1/layer2/runs/{run_id}"]["get"]
    quality_path = document["paths"]["/api/v1/layer2/runs/{run_id}/quality-report"]["get"]
    assert quality_path["operationId"] == "getLayer2RunQualityReportV1"
    assert quality_path["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/QualityReportSummary"
    }
    assert quality_path["responses"]["404"] == {"$ref": "#/components/responses/Error"}
    summary = document["components"]["schemas"]["QualityReportSummary"]
    assert summary["additionalProperties"] is False
    assert FORBIDDEN_QUALITY_SUMMARY_FIELDS.isdisjoint(summary["properties"])
    status_schema = document["components"]["schemas"]["ProcessingRunStatus"]
    for field in (
        "current_phase",
        "accepted_count",
        "quarantined_count",
        "dataset_disposition",
        "normalized_artifact_ref",
        "quality_report_ref",
    ):
        assert field in status_schema["properties"]
        assert field not in status_schema["required"]
    assert status_path["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ProcessingRunStatus"
    }


@pytest.mark.contract
def test_get_status_after_quality_exposes_optional_progress_without_secrets() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    response = status_client(store).get(f"/api/v1/layer2/runs/{run_id}", headers=status_headers())
    assert response.status_code == 200
    body = response.json()
    view = ProcessingRunStatusView.model_validate(body)
    assert view.status.value == "READY_FOR_ENTITY_RESOLUTION"
    assert view.current_phase is not None
    assert view.current_phase.value == "COMPLETE"
    assert view.quarantined_count == 1
    assert (view.accepted_count or 0) + (view.warning_count or 0) == 9
    assert view.dataset_disposition is not None
    assert view.dataset_disposition.value == "PASS_WITH_WARNINGS"
    assert view.normalized_artifact_ref
    assert view.quality_report_ref
    assert view.committed_batch_count == 4
    assert view.extracted_record_count == 10
    assert FORBIDDEN_RUN_STATUS_FIELDS.isdisjoint(body)
    assert "password" not in str(body)
    assert "clean@example.com" not in str(body)


@pytest.mark.contract
def test_get_quality_report_is_summary_only() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    process_structured(store, gold_access()).execute(TENANT, run_id)
    response = status_client(store).get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(),
    )
    assert response.status_code == 200
    body = response.json()
    view = QualityReportSummaryView.model_validate(body)
    assert view.dataset_disposition.value == "PASS_WITH_WARNINGS"
    assert view.quarantined_count == 1
    assert view.accepted_count + view.warning_count == 9
    assert view.policy_version
    assert FORBIDDEN_QUALITY_SUMMARY_FIELDS.isdisjoint(body)
    assert "clean@example.com" not in str(body)
    assert "Clean Customer" not in str(body)


@pytest.mark.contract
def test_quality_report_404_uses_stable_not_found_envelope() -> None:
    store = queued_intake_store()
    ingest_valid_run(store)
    client = status_client(store)
    missing = client.get(
        f"/api/v1/layer2/runs/{uuid4()}/quality-report",
        headers=status_headers(),
    )
    assert missing.status_code == 404
    envelope = ErrorEnvelope.model_validate(missing.json())
    assert envelope.code == "NOT_FOUND"
    queued_id = next(iter(store.runs))
    queued = client.get(
        f"/api/v1/layer2/runs/{queued_id}/quality-report",
        headers=status_headers(),
    )
    assert queued.status_code == 404
    assert ErrorEnvelope.model_validate(queued.json()).code == "NOT_FOUND"
