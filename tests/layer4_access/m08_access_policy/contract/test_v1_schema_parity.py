import json
from pathlib import Path

from jsonschema import Draft202012Validator

from data_platform.layer4_access.m08_access_policy.public.v1 import PolicyDecisionV1
from tests.layer4_access.support.access_policy_support import snapshot


def test_policy_decision_dump_validates_design_schema() -> None:
    root = Path("specs/l4-m08-access-policy/contracts")
    schema = json.loads((root / "policy-decision-v1.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    value = PolicyDecisionV1(
        request_id="r", attempt_id="a", policy=snapshot(), decision="DENY", reason_code="DENIED"
    )
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
        value.model_dump(mode="json")
    )
