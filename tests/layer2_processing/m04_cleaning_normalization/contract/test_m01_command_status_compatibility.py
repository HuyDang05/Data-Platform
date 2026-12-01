import json
from pathlib import Path

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)


def test_m01_normalize_command_remains_reference_only_and_routes_to_m04() -> None:
    path = Path(
        "specs/l2-m01-processing-workflow/contracts/examples/processing-step-command-v1.json"
    )
    payload = json.loads(path.read_text("utf-8"))
    payload["input_artifacts"][0]["artifact_kind"] = "RAW_ENVELOPE_BATCH"
    command = ProcessingStepCommandV1.model_validate(payload)
    assert command.target_module == "L2-M04"
    assert command.operation == "NORMALIZE_DATA"
    assert "body" not in command.model_dump_json()
