import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parents[3]


def test_problem_schema_and_openapi_are_machine_readable() -> None:
    contracts = ROOT / "specs/004-l5-m01-management-gateway/contracts"
    schema = json.loads((contracts / "management-problem-v1.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    document = yaml.safe_load((contracts / "openapi-management-gateway-v1.yaml").read_text())
    assert document["openapi"] == "3.1.0"
    assert len(document["paths"]) >= 10
