import time

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.canonicalization import (
    canonical_json,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.evidence import (
    MAX_EVIDENCE_BYTES,
    sanitize_evidence,
)


@pytest.mark.unit
def test_payload_memory_and_latency_bounds() -> None:
    items = [{"kind": "COLUMN", "identity": f"t.c{index}"} for index in range(1000)]
    started = time.perf_counter()
    payload = canonical_json(items)
    assert time.perf_counter() - started < 1.0
    assert len(payload) < 1_048_576
    bounded = sanitize_evidence({"warning_codes": ["x" * (MAX_EVIDENCE_BYTES + 1)]})
    assert len(bounded.serialized) <= MAX_EVIDENCE_BYTES
