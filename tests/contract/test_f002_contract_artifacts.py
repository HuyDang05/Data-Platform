"""Executable validation and compatibility evidence for reviewed F002 contracts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from scripts.verify_contracts import (
    F001_REVIEWED_OPENAPI,
    F001_REVIEWED_QUEUE_SCHEMA,
    F002_REVIEWED_OPENAPI,
    F002_REVIEWED_QUEUE_SCHEMA,
    ContractViolation,
    verify_reviewed_f002_contracts,
)


@pytest.mark.contract
def test_f002_openapi_and_operation_task_v1_are_valid_and_f001_compatible() -> None:
    report = verify_reviewed_f002_contracts()

    assert report.openapi_operations == 12
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.queue_examples == 1
    assert report.queue_v1_compatible is True
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f002_openapi_rejects_external_references(tmp_path: Path) -> None:
    document = yaml.safe_load(F002_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    document["paths"]["/api/v2/sources"]["get"]["responses"]["200"] = {
        "$ref": "https://example.invalid/response.yaml"
    }
    changed = tmp_path / "openapi.yaml"
    changed.write_text(yaml.safe_dump(document), encoding="utf-8")

    with pytest.raises(ContractViolation, match="external reference is forbidden"):
        verify_reviewed_f002_contracts(openapi_path=changed)


@pytest.mark.contract
def test_f002_queue_contract_rejects_drift_from_operation_task_v1(tmp_path: Path) -> None:
    document = json.loads(F002_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))
    document["properties"]["producer"]["const"] = "f002-only-producer"
    changed = tmp_path / "operation-task.schema.json"
    changed.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(ContractViolation, match=r"f002\.operation-task-v1"):
        verify_reviewed_f002_contracts(queue_schema_path=changed)


@pytest.mark.contract
def test_f001_contract_artifacts_are_inputs_to_compatibility_gate() -> None:
    report = verify_reviewed_f002_contracts(
        f001_openapi_path=F001_REVIEWED_OPENAPI,
        f001_queue_schema_path=F001_REVIEWED_QUEUE_SCHEMA,
    )

    assert report.queue_v1_compatible and report.versioned_http_surfaces
