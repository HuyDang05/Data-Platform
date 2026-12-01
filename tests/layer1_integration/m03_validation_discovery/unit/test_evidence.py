import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    ProhibitedContent,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.evidence import (
    MAX_EVIDENCE_BYTES,
    fingerprint_native_error,
    sanitize_evidence,
)


@pytest.mark.unit
def test_sanitize_before_size_and_native_fingerprint() -> None:
    evidence = sanitize_evidence({"code": "X", "warning_codes": ["x" * MAX_EVIDENCE_BYTES]})
    assert evidence.truncated
    assert len(evidence.serialized) <= MAX_EVIDENCE_BYTES
    assert evidence.original_size > MAX_EVIDENCE_BYTES
    assert fingerprint_native_error(ValueError("safe")) == fingerprint_native_error(
        ValueError("safe")
    )
    with pytest.raises(ProhibitedContent):
        sanitize_evidence({"password": "canary"})
