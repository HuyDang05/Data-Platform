"""Reviewed F009 OpenAPI additive fields and structured-processing schemas."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from scripts.verify_contracts import (
    F009_COMPLETED_SCHEMA,
    F009_MANIFEST_SCHEMA,
    F009_NORMALIZED_SCHEMA,
    F009_QUALITY_SCHEMA,
    F009_REVIEWED_OPENAPI,
    F009_TASK_SCHEMA,
    verify_reviewed_f009_contracts,
)

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_f009_openapi_and_json_schemas_are_valid() -> None:
    report = verify_reviewed_f009_contracts()
    assert report.openapi_operations >= 2
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f009_http_stays_layer2_v1_and_adds_quality_report() -> None:
    document = yaml.safe_load(F009_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    assert all(path.startswith("/api/v1/layer2/") for path in paths)
    assert "/api/v1/layer2/runs/{run_id}" in paths
    assert "/api/v1/layer2/runs/{run_id}/quality-report" in paths
    assert not any(path.startswith("/api/v9") for path in paths)
    status = document["components"]["schemas"]["ProcessingRunStatus"]
    assert status["additionalProperties"] is False
    assert "READY_FOR_ENTITY_RESOLUTION" in status["properties"]["status"]["enum"]
    assert "SUCCEEDED" not in status["properties"]["status"]["enum"]
    assert "current_phase" in status["properties"]


@pytest.mark.contract
def test_f009_json_schemas_forbid_extra_properties_and_secrets() -> None:
    for relative in (
        F009_TASK_SCHEMA,
        F009_NORMALIZED_SCHEMA,
        F009_MANIFEST_SCHEMA,
        F009_COMPLETED_SCHEMA,
        F009_QUALITY_SCHEMA,
    ):
        schema = json.loads(Path(relative).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        assert schema["additionalProperties"] is False
        dumped = json.dumps(schema)
        assert "password" not in dumped
        assert "connection_string" not in dumped

    task = json.loads(F009_TASK_SCHEMA.read_text(encoding="utf-8"))
    assert task["properties"]["operation"]["const"] == "structured_processing"
    assert "sql" not in task["properties"]
    completed = json.loads(F009_COMPLETED_SCHEMA.read_text(encoding="utf-8"))
    assert "normalized_records" not in completed["properties"]
    assert completed["properties"]["event_type"]["const"] == (
        "layer2.structured_processing.completed"
    )
