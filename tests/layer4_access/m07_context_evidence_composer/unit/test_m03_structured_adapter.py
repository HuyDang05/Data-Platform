from data_platform.layer4_access.m07_context_evidence_composer.infrastructure.m03_structured import (
    adapt_m03,
)
from tests.layer4_access.support.context_evidence_composer_support import request


def test_accepted_fact_becomes_one_exact_assertion() -> None:
    value = request()
    batch = adapt_m03(value, value.branch_outcomes[0])
    assert len(batch.assertions) == 1
    assert batch.assertions[0].typed_value == "SHIPPED"
