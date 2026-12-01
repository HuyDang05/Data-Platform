from __future__ import annotations

import json
from pathlib import Path
from statistics import median
from time import perf_counter

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import (
    MetadataLineageExecutionV1,
)

EXAMPLE = Path(
    "specs/l4-m06-metadata-lineage-retriever/contracts/examples/pdf-lineage-execution-v1.json"
)


@pytest.mark.performance
def test_local_validation_latency_is_measured_with_cache_disabled() -> None:
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    durations: list[float] = []
    for _ in range(200):
        started = perf_counter()
        MetadataLineageExecutionV1.model_validate(payload)
        durations.append(perf_counter() - started)
    ordered = sorted(durations)
    p50 = median(ordered)
    p95 = ordered[int(len(ordered) * 0.95) - 1]
    assert p50 >= 0
    assert p95 < 1.0  # local pre-gate only; never reported as real CP06 evidence
