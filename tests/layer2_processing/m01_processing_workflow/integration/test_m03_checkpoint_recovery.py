import json
from pathlib import Path

import pytest

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)


@pytest.mark.integration
def test_m01_m03_retry_preserves_effect_and_advances_fence_checkpoint() -> None:
    root = Path("specs/l2-m01-processing-workflow/contracts/examples")
    initial = ProcessingStepCommandV1.model_validate(
        json.loads((root / "processing-step-command-m03-v1.json").read_text())
    )
    resume = ProcessingStepCommandV1.model_validate(
        json.loads((root / "processing-step-command-m03-resume-v1.json").read_text())
    )
    assert resume.semantic_effect_key == initial.semantic_effect_key
    assert resume.fencing_token > initial.fencing_token
    assert resume.checkpoint is not None
