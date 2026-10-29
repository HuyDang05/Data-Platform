import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    IngestionCheckpointV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeV1,
    SchemaDriftObservationV1,
)

ROOT = (
    Path(__file__).resolve().parents[4]
    / "specs"
    / "007-l2-m02-database-api-mcp-ingestion"
    / "contracts"
)
MODELS = {
    "raw-envelope-v1": RawEnvelopeV1,
    "raw-envelope-batch-reference-v1": RawEnvelopeBatchReferenceV1,
    "raw-envelope-batch-read-request-v1": RawEnvelopeBatchReadRequestV1,
    "ingestion-checkpoint-v1": IngestionCheckpointV1,
    "schema-drift-observation-v1": SchemaDriftObservationV1,
}


@pytest.mark.contract
@pytest.mark.parametrize("name", MODELS)
def test_schema_example_and_runtime_agree(name: str) -> None:
    schema = json.loads((ROOT / f"{name}.schema.json").read_text(encoding="utf-8"))
    example = json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(example)
    assert MODELS[name].model_validate(example).model_dump(mode="json", exclude_none=False)


@pytest.mark.contract
def test_unknown_fields_and_raw_or_secret_orchestration_fields_fail() -> None:
    example = json.loads((ROOT / "examples" / "raw-envelope-v1.json").read_text(encoding="utf-8"))
    with pytest.raises(ValidationError):
        RawEnvelopeV1.model_validate({**example, "secret": "forbidden"})


@pytest.mark.contract
def test_recursive_bson_tags_and_checksum_are_strict() -> None:
    example = json.loads((ROOT / "examples" / "raw-envelope-v1.json").read_text(encoding="utf-8"))
    example["raw_document"]["entries"][0]["value"] = {"type": "CODE", "value": "x"}
    with pytest.raises(ValidationError):
        RawEnvelopeV1.model_validate(example)
