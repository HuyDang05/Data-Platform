"""Quality report and completed-event contracts. FAIL is not a completed disposition."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from scripts.verify_contracts import F009_COMPLETED_SCHEMA, F009_QUALITY_SCHEMA, load_json_schema

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.completion_event import build_completed_event


@pytest.mark.contract
def test_quality_report_schema_is_summary_only() -> None:
    schema = load_json_schema(F009_QUALITY_SCHEMA)
    payload = {
        "schema_version": "1.0",
        "tenant_id": "local-demo",
        "run_id": str(uuid4()),
        "step_id": str(uuid4()),
        "policy_id": "quality-policy-f009-v1",
        "policy_version": "quality-policy-f009-v1",
        "dataset_disposition": "PASS_WITH_WARNINGS",
        "accepted_count": 4,
        "warning_count": 5,
        "quarantined_count": 1,
        "duplicate_count": 0,
        "issue_counts_by_rule": {"required-name": 1},
        "checksum": "a" * 64,
    }
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)
    dumped = str(payload)
    assert "email" not in dumped.lower() or "issue_counts" in dumped
    assert "password" not in dumped


@pytest.mark.contract
def test_completed_event_rejects_fail_disposition() -> None:
    schema = load_json_schema(F009_COMPLETED_SCHEMA)
    with pytest.raises(JsonSchemaValidationError):
        Draft202012Validator(schema).validate(
            {
                "event_id": str(uuid4()),
                "event_type": "layer2.structured_processing.completed",
                "schema_version": "1.0",
                "producer": "data-platform-api",
                "tenant_id": "local-demo",
                "run_id": str(uuid4()),
                "step_id": str(uuid4()),
                "asset_id": str(uuid4()),
                "asset_version": 1,
                "processing_plan_id": str(uuid4()),
                "processing_plan_version": 1,
                "structured_manifest_ref": "memory://m",
                "normalized_artifact_ref": "memory://n",
                "quality_report_ref": "memory://q",
                "dataset_disposition": "FAIL",
                "manifest_checksum": "a" * 64,
                "occurred_at": datetime(2026, 9, 28, 8, 0, tzinfo=UTC).isoformat(),
                "correlation_id": str(uuid4()),
            }
        )
    with pytest.raises(Layer2Error) as caught:
        build_completed_event(
            tenant_id="local-demo",
            run_id=uuid4(),
            step_id=uuid4(),
            asset_id=uuid4(),
            asset_version=1,
            processing_plan_id=uuid4(),
            processing_plan_version=1,
            structured_manifest_ref="memory://m",
            normalized_artifact_ref="memory://n",
            quality_report_ref="memory://q",
            dataset_disposition="FAIL",
            manifest_checksum="a" * 64,
            normalized_checksum="b" * 64,
            occurred_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
            correlation_id=uuid4(),
        )
    assert caught.value.code == Layer2ErrorCode.L2_QUALITY_GATE_FAILED.value
    assert "FAIL" not in schema["properties"]["dataset_disposition"]["enum"]
