"""Structured-processing task is reference-only."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from pydantic import ValidationError
from scripts.verify_contracts import F009_TASK_SCHEMA, load_json_schema

from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1
from unit.layer2.conftest_f008 import CORRELATION, TENANT

RUN_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa01"
COMMAND_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa02"


def _valid_task() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "structured_processing",
        "tenant_id": TENANT,
        "run_id": RUN_ID,
        "command_id": COMMAND_ID,
        "correlation_id": str(CORRELATION),
        "route": "STRUCTURED_EXTRACTION",
        "published_at": datetime(2026, 9, 28, 8, 0, tzinfo=UTC).isoformat(),
    }


@pytest.mark.contract
def test_structured_task_validates_schema_and_model() -> None:
    schema = load_json_schema(F009_TASK_SCHEMA)
    payload = _valid_task()
    Draft202012Validator(schema).validate(payload)
    task = Layer2StructuredProcessingTaskV1.model_validate(payload)
    assert task.operation == "structured_processing"
    dumped = task.model_dump(mode="json")
    assert "sql" not in dumped
    assert "password" not in dumped
    assert "records" not in dumped
    assert "plan" not in dumped


@pytest.mark.contract
@pytest.mark.parametrize("extra", ["sql", "credential", "records", "plan", "password"])
def test_structured_task_rejects_sql_credential_records_and_plan(extra: str) -> None:
    payload = _valid_task()
    payload[extra] = "forbidden"
    schema = load_json_schema(F009_TASK_SCHEMA)
    with pytest.raises(JsonSchemaValidationError):
        Draft202012Validator(schema).validate(payload)
    with pytest.raises(ValidationError):
        Layer2StructuredProcessingTaskV1.model_validate(payload)
