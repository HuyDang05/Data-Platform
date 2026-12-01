from data_platform.layer4_access.m07_context_evidence_composer import (
    build_context_evidence_composer,
)
from tests.layer4_access.support.context_evidence_composer_support import request


def test_exact_order_composes_supported_answer() -> None:
    result = build_context_evidence_composer(enabled=True).compose(request())
    assert result.execution_disposition == "COMPOSED"
    assert result.content_status == "ANSWERED"
    assert result.assertions[0].subject_id == "order-1"
    assert len(result.support_links) == 1


def test_missing_planned_lineage_fails_required_dependency() -> None:
    result = build_context_evidence_composer(enabled=True).compose(request(include_lineage=False))
    assert result.content_status == "INSUFFICIENT_EVIDENCE"
