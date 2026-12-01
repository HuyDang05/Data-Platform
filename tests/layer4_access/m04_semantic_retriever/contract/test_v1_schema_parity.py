import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from data_platform.layer4_access.m04_semantic_retriever.public.v1 import (
    SemanticExecutionRequestV1,
    SemanticRetrievalResultV1,
)

ROOT = Path("specs/l4-m04-semantic-retriever/contracts")


def test_schemas_and_examples_are_machine_verifiable() -> None:
    schemas = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in ROOT.glob("*.schema.json")
    }
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    pairs = (
        ("lexical-execution-v1.json", "semantic-execution-v1.schema.json"),
        ("hybrid-success-v1.json", "semantic-result-v1.schema.json"),
        ("policy-filter-unsupported-v1.json", "semantic-result-v1.schema.json"),
    )
    for example, schema in pairs:
        value = json.loads((ROOT / "examples" / example).read_text(encoding="utf-8"))
        Draft202012Validator(schemas[schema]).validate(value)


def test_examples_validate_against_public_models() -> None:
    execution = json.loads(
        (ROOT / "examples/lexical-execution-v1.json").read_text(encoding="utf-8")
    )
    success = json.loads((ROOT / "examples/hybrid-success-v1.json").read_text(encoding="utf-8"))
    blocked = json.loads(
        (ROOT / "examples/policy-filter-unsupported-v1.json").read_text(encoding="utf-8")
    )
    SemanticExecutionRequestV1.model_validate(execution)
    SemanticRetrievalResultV1.model_validate(success)
    SemanticRetrievalResultV1.model_validate(blocked)


def test_unknown_major_and_unknown_fields_fail_closed() -> None:
    value = json.loads((ROOT / "examples/lexical-execution-v1.json").read_text(encoding="utf-8"))
    value["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        SemanticExecutionRequestV1.model_validate(value)
    value["schema_version"] = "1.0"
    value["raw_vector"] = [1.0]
    with pytest.raises(ValidationError):
        SemanticExecutionRequestV1.model_validate(value)
