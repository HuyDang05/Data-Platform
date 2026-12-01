import json
from pathlib import Path

import jsonschema

ROOT = Path("specs/013-l2-m08-quality-review-publication/contracts")


def test_all_planning_schemas_are_valid_draft_2020_12() -> None:
    for path in ROOT.glob("*.schema.json"):
        jsonschema.Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


def test_quality_example_validates() -> None:
    schema = json.loads((ROOT / "quality-v1.schema.json").read_text(encoding="utf-8"))
    example = json.loads((ROOT / "examples/quality-pass.json").read_text(encoding="utf-8"))
    jsonschema.validate(example, schema)
