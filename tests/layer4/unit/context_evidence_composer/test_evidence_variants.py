from tests.layer4.context_evidence_composer_support import request

from data_platform.layer4.context_evidence_composer.adapters.m03_structured import adapt_m03


def test_structured_adapter_preserves_only_published_payload() -> None:
    value = request()
    batch = adapt_m03(value, value.branch_outcomes[0])
    assert len(batch.evidence) == 1
    assert batch.evidence[0].payload["disposition"] == "ACCEPTED"
    assert "raw_query" not in batch.evidence[0].payload
