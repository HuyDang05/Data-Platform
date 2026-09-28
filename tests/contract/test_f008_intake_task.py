"""Intake task envelope matches F008 v1 schema."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError
from scripts.verify_contracts import F008_TASK_SCHEMA, load_json_schema

from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1
from unit.layer2.conftest_f008 import CORRELATION, TENANT, valid_published_event


@pytest.mark.contract
def test_intake_task_example_validates_schema_and_model() -> None:
    schema = load_json_schema(F008_TASK_SCHEMA)
    Draft202012Validator.check_schema(schema)
    payload = {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "intake_published_asset",
        "tenant_id": TENANT,
        "correlation_id": str(CORRELATION),
        "published_at": datetime(2026, 9, 28, 8, 0, tzinfo=UTC).isoformat(),
        "event": valid_published_event(),
    }
    Draft202012Validator(schema).validate(payload)
    task = Layer2IntakeTaskV1.model_validate(payload)
    assert task.operation == "intake_published_asset"
    assert "plan_fingerprint" not in task.event


@pytest.mark.contract
def test_intake_task_rejects_wrong_operation() -> None:
    with pytest.raises(ValidationError):
        Layer2IntakeTaskV1.model_validate(
            {
                "schema_version": "1.0",
                "producer": "data-platform-api",
                "operation": "catalog_publish",
                "tenant_id": TENANT,
                "correlation_id": str(CORRELATION),
                "published_at": datetime(2026, 9, 28, 8, 0, tzinfo=UTC).isoformat(),
                "event": valid_published_event(),
            }
        )
