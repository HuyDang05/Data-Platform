from data_platform.layer4_access.m07_context_evidence_composer import (
    build_context_evidence_composer,
)
from tests.layer4_access.support.context_evidence_composer_support import request


def test_disabled_facade_returns_safe_code_and_no_content() -> None:
    result = build_context_evidence_composer().compose(request())
    assert result.safe_error is not None
    assert result.safe_error.code == "L4-M07-CAPABILITY-NOT-READY"
    assert not result.evidence and not result.assertions
    serialized = result.model_dump_json()
    assert "SHIPPED" not in serialized
