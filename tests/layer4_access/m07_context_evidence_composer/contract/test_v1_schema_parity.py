import json
from pathlib import Path

from jsonschema import Draft202012Validator

from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposedContextV1,
    ComposeEvidenceRequestV1,
)

ROOT = Path("specs/l4-m07-context-evidence-composer/contracts")


def test_schemas_and_examples_are_machine_verifiable() -> None:
    request_schema = json.loads((ROOT / "compose-request-v1.schema.json").read_text())
    context_schema = json.loads((ROOT / "composed-context-v1.schema.json").read_text())
    Draft202012Validator.check_schema(request_schema)
    Draft202012Validator.check_schema(context_schema)
    request_data = json.loads((ROOT / "examples/compose-request-hybrid-v1.json").read_text())
    Draft202012Validator(request_schema).validate(request_data)
    ComposeEvidenceRequestV1.model_validate(request_data)
    for name in ("exact-order-answered-v1.json", "missing-edge-insufficient-v1.json"):
        data = json.loads((ROOT / "examples" / name).read_text())
        Draft202012Validator(context_schema).validate(data)
        ComposedContextV1.model_validate(data)
