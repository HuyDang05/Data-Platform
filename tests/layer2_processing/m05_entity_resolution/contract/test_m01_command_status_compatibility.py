import json
from pathlib import Path

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)


def test_m01_resolve_entities_command_is_reference_only_and_routes_to_m05() -> None:
    path = Path(
        "specs/l2-m01-processing-workflow/contracts/examples/processing-step-command-v1.json"
    )
    payload = json.loads(path.read_text("utf-8"))
    payload.update(operation="RESOLVE_ENTITIES", target_module="L2-M05", source_handoff=None)
    payload["input_artifacts"][0].update(
        artifact_kind="NORMALIZATION_BATCH", checksum_sha256="a" * 64
    )
    command = ProcessingStepCommandV1.model_validate(payload)
    assert command.target_module == "L2-M05"
    assert command.operation == "RESOLVE_ENTITIES"
    assert "body" not in command.model_dump_json()
