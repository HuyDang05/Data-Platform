import pytest

from data_platform.layer4_access.m07_context_evidence_composer.domain import render_statement
from data_platform.layer4_access.m07_context_evidence_composer.infrastructure.m03_structured import (
    adapt_m03,
)
from tests.layer4_access.support.context_evidence_composer_support import request


def test_assertion_names_exact_support_and_starts_with_missing_lineage() -> None:
    value = request()
    batch = adapt_m03(value, value.branch_outcomes[0])
    assert batch.assertions[0].support_ids == (batch.evidence[0].evidence_id,)
    assert batch.assertions[0].lineage_completeness == "MISSING"


def test_template_refuses_new_governed_conclusion() -> None:
    with pytest.raises(ValueError):
        render_statement("approval", True)
