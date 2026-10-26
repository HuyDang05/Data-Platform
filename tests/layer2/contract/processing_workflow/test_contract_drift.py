import json
from pathlib import Path

from data_platform.layer2.processing_workflow.public.v1 import (
    ManifestIntakeReceiptV1,
    ProcessingRunStatusV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
    WorkflowControlCommandV1,
)
from data_platform.layer2.processing_workflow.public.v1.registry import supports


def test_runtime_required_fields_cover_reviewed_contracts() -> None:
    root = Path("specs/006-l2-m01-processing-orchestrator/contracts")
    pairs = {
        "manifest-intake-receipt-v1.schema.json": ManifestIntakeReceiptV1,
        "processing-run-status-v1.schema.json": ProcessingRunStatusV1,
        "processing-step-command-v1.schema.json": ProcessingStepCommandV1,
        "processing-step-status-v1.schema.json": ProcessingStepStatusV1,
        "workflow-control-command-v1.schema.json": WorkflowControlCommandV1,
    }
    for filename, model in pairs.items():
        reviewed = json.loads((root / filename).read_text(encoding="utf-8"))
        runtime = model.model_json_schema()
        assert set(reviewed["required"]) <= set(runtime["properties"])
        assert set(runtime["properties"]) == set(reviewed["properties"])


def test_version_registry_is_exact() -> None:
    assert supports("PROCESSING_STEP_COMMAND", "1.0")
    assert not supports("PROCESSING_STEP_COMMAND", "2.0")
    assert not supports("UNKNOWN", "1.0")
