import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path("specs/009-data-cleaning-normalization/contracts")


def test_contract_schemas_are_draft_2020_12_and_examples_validate() -> None:
    schema = json.loads((ROOT / "normalization-contracts-v1.schema.json").read_text("utf-8"))
    upstream = json.loads((ROOT / "upstream-normalization-input-v1.schema.json").read_text("utf-8"))
    examples = json.loads((ROOT / "examples/normalization-boundary-v1.json").read_text("utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator.check_schema(upstream)
    validator = Draft202012Validator(schema)
    for name in ("policy", "record", "checkpoint"):
        validator.validate(examples[name])


def test_closed_state_schema_rejects_value_on_non_valid_state() -> None:
    schema = json.loads((ROOT / "normalization-contracts-v1.schema.json").read_text("utf-8"))
    field = {
        "field_id": "field",
        "canonical_path": "x",
        "state": "MISSING",
        "value": {"kind": "TEXT", "value": "invented"},
        "evidence": {
            "upstream_artifact": {
                "artifact_id": "a",
                "artifact_kind": "RAW_ENVELOPE_BATCH",
                "artifact_version": "1",
                "checksum": "a" * 64,
            },
            "source_identity": "r",
            "source_path": "x",
        },
        "transformation_reason": "SOURCE_MISSING",
        "event_ids": [],
        "observation_ids": [],
        "field_checksum": "b" * 64,
    }
    field_schema = {"$schema": schema["$schema"], "$defs": schema["$defs"], "$ref": "#/$defs/field"}
    assert list(Draft202012Validator(field_schema).iter_errors(field))
