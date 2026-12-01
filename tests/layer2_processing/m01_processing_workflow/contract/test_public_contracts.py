# ruff: noqa: ANN001

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ManifestIntakeReceiptV1,
    ProcessingRunStatusV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
    WorkflowControlCommandV1,
)

ROOT = Path("specs/l2-m01-processing-workflow/contracts/examples")
CASES = {
    "manifest-intake-receipt-v1.json": ManifestIntakeReceiptV1,
    "processing-run-status-v1.json": ProcessingRunStatusV1,
    "processing-step-command-v1.json": ProcessingStepCommandV1,
    "processing-step-status-v1.json": ProcessingStepStatusV1,
    "workflow-control-command-v1.json": WorkflowControlCommandV1,
}


@pytest.mark.contract
@pytest.mark.parametrize(("filename", "model"), CASES.items())
def test_reviewed_examples_are_runtime_valid(filename, model) -> None:
    value = json.loads((ROOT / filename).read_text(encoding="utf-8"))
    assert model.model_validate(value).schema_version == "1.0"


@pytest.mark.contract
def test_contracts_reject_unknown_and_payload_fields() -> None:
    value = json.loads((ROOT / "workflow-control-command-v1.json").read_text(encoding="utf-8"))
    value["raw_payload"] = {"secret": "forbidden"}
    with pytest.raises(ValidationError):
        WorkflowControlCommandV1.model_validate(value)
