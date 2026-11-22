from tests.layer4.context_evidence_composer_support import request

from data_platform.layer4.context_evidence_composer.adapters.m06_lineage import adapt_m06


def test_complete_lineage_is_preserved_without_locator_invention() -> None:
    value = request()
    batch = adapt_m06(value, value.branch_outcomes[1])
    assert batch.evidence[0].payload["completeness"] == "COMPLETE"
    assert "locator" not in batch.evidence[0].payload
