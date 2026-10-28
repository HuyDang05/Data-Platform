import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path("specs/010-entity-resolution-linkage/contracts")


def load(name: str) -> dict[str, object]:
    return json.loads((ROOT / name).read_text("utf-8"))


def test_contract_schemas_are_draft_2020_12_and_examples_validate() -> None:
    schemas = [
        load("entity-resolution-contracts-v1.schema.json"),
        load("upstream-entity-resolution-input-v1.schema.json"),
        load("review-outcome-input-v1.schema.json"),
    ]
    for schema in schemas:
        Draft202012Validator.check_schema(schema)

    validator = Draft202012Validator(schemas[0])
    examples = load("examples/entity-resolution-boundary-v1.json")
    for name in (
        "policy",
        "member",
        "document_mention",
        "candidate",
        "decision",
        "hard_conflict_decision",
        "snapshot",
        "split_transition",
        "evaluation",
    ):
        validator.validate(examples[name])


def test_closed_contract_rejects_unknown_fields_and_major_versions() -> None:
    validator = Draft202012Validator(load("entity-resolution-contracts-v1.schema.json"))
    policy = load("examples/entity-resolution-boundary-v1.json")["policy"]
    for mutation in (
        {**policy, "schema_version": "2.0"},
        {**policy, "document_body": "forbidden"},
    ):
        with pytest.raises(ValidationError):
            validator.validate(mutation)

    changed = copy.deepcopy(policy)
    changed["limits"]["max_candidates_per_member"] = 201
    with pytest.raises(ValidationError):
        validator.validate(changed)
