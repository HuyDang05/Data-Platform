"""M01 command and reference-only M03 status compatibility."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)

ROOT = Path("specs/l2-m01-processing-workflow/contracts/examples")


def _load(name: str) -> dict[str, object]:
    value = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


@pytest.mark.contract
def test_initial_and_resume_commands_preserve_effect_and_advance_fence() -> None:
    initial = ProcessingStepCommandV1.model_validate(_load("processing-step-command-m03-v1.json"))
    resume = ProcessingStepCommandV1.model_validate(
        _load("processing-step-command-m03-resume-v1.json")
    )
    assert initial.target_module == resume.target_module == "L2-M03"
    assert initial.operation == resume.operation == "EXTRACT_DOCUMENT"
    assert initial.semantic_effect_key == resume.semantic_effect_key
    assert resume.fencing_token > initial.fencing_token
    assert initial.checkpoint is None
    assert resume.checkpoint is not None


@pytest.mark.contract
def test_m03_status_contains_references_and_no_document_body() -> None:
    payload = {
        "schema_version": "1.0",
        "message_type": "PROCESSING_STEP_STATUS",
        "status_id": "00000000-0000-4000-8000-000000006503",
        "command_id": "00000000-0000-4000-8000-000000006303",
        "organization_id": "acme-data",
        "run_id": "00000000-0000-4000-8000-000000006001",
        "step_run_id": "00000000-0000-4000-8000-000000006103",
        "producer_module": "L2-M03",
        "state": "SUCCEEDED",
        "attempt": 1,
        "fencing_token": 1,
        "retryable": False,
        "reason_code": None,
        "checkpoint": None,
        "output_artifacts": [],
        "evidence": [],
        "effect_receipt_id": "a" * 64,
        "occurred_at": "2026-10-27T01:00:00Z",
        "correlation": {
            "correlation_id": "00000000-0000-4000-8000-000000006900",
            "causation_id": "00000000-0000-4000-8000-000000006303",
        },
    }
    status = ProcessingStepStatusV1.model_validate(payload)
    assert "document_body" not in status.model_dump(mode="json")
