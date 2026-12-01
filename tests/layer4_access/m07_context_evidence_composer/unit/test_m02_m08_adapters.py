from data_platform.layer4_access.m07_context_evidence_composer.infrastructure.m02_plan import (
    binding_values,
)
from data_platform.layer4_access.m07_context_evidence_composer.infrastructure.m08_context import (
    validate_authority,
)
from tests.layer4_access.support.context_evidence_composer_support import request


def test_plan_binding_and_authority_are_exact() -> None:
    value = request()
    validate_authority(value)
    assert binding_values(value, value.branch_outcomes[0])[:2] == ("org-a", "orders")
