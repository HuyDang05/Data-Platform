from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from data_platform.layer4_access.m03_structured_retriever.public.v1 import (
    StructuredRetrievalResultV1,
)

ROOT = Path("specs/l4-m03-structured-retriever/contracts")


@pytest.mark.contract
def test_design_schemas_and_examples_are_valid() -> None:
    schemas = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in ROOT.glob("*.schema.json")
    }
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    result = Draft202012Validator(schemas["structured-result-v1.schema.json"])
    for path in (ROOT / "examples").glob("*.json"):
        result.validate(json.loads(path.read_text(encoding="utf-8")))


@pytest.mark.contract
def test_public_result_matches_success_example_and_rejects_unknown_fields() -> None:
    value = json.loads((ROOT / "examples/exact-entity-success-v1.json").read_text())
    assert StructuredRetrievalResultV1.model_validate(value).status == "SUCCEEDED"
    value["unknown"] = True
    with pytest.raises(ValidationError):
        StructuredRetrievalResultV1.model_validate(value)


@pytest.mark.contract
def test_unknown_major_is_rejected() -> None:
    value = json.loads((ROOT / "examples/filter-unsupported-v1.json").read_text())
    value["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        StructuredRetrievalResultV1.model_validate(value)
