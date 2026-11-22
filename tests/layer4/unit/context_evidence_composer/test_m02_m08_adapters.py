from tests.layer4.context_evidence_composer_support import request

from data_platform.layer4.context_evidence_composer.adapters.m02_plan import binding_values
from data_platform.layer4.context_evidence_composer.adapters.m08_context import validate_authority


def test_plan_binding_and_authority_are_exact() -> None:
    value = request()
    validate_authority(value)
    assert binding_values(value, value.branch_outcomes[0])[:2] == ("org-a", "orders")
