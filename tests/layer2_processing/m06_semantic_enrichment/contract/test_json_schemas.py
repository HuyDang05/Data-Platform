import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ModuleInputBundleV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import EvidenceSliceV1
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    EnrichmentValueV1,
    SemanticBatchReferenceV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1 import ReviewOutcomeV1

SCHEMA_ROOT = Path("specs/l2-m06-semantic-enrichment/contracts")


@pytest.mark.contract
@pytest.mark.parametrize(
    "path",
    sorted(SCHEMA_ROOT.glob("*.schema.json")),
    ids=lambda value: value.name,
)
def test_reviewed_planning_schemas_are_valid_draft_2020_12(path: Path) -> None:
    Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


@pytest.mark.contract
@pytest.mark.parametrize(
    "model",
    [
        ModuleInputBundleV1,
        EvidenceSliceV1,
        ReviewOutcomeV1,
        EnrichmentValueV1,
        SemanticBatchReferenceV1,
    ],
)
def test_runtime_contracts_emit_strict_json_schema(model: type) -> None:
    schema = model.model_json_schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
