import json
from pathlib import Path

import pytest

from data_platform.layer2.database_api_mcp_ingestion.infrastructure.messaging.serialization import (
    deserialize_command,
)
from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1

ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.contract
def test_m01_recovery_fixture_keeps_effect_and_carries_checkpoint() -> None:
    path = (
        ROOT
        / "specs"
        / "006-l2-m01-processing-orchestrator"
        / "contracts"
        / "examples"
        / "processing-step-command-m02-resume-v1.json"
    )
    payload = path.read_bytes()
    command = deserialize_command(payload)
    assert isinstance(command, ProcessingStepCommandV1)
    assert command.target_module == "L2-M02"
    assert command.attempt == 2 and command.fencing_token == 2
    assert command.checkpoint is not None and command.checkpoint.owner_module == "L2-M02"
    assert "raw_document" not in json.dumps(command.model_dump(mode="json"))
