"""Cold/warm top-10 latency distribution for the exact paths.

The SQLite twin only proves the measurement harness (repetitions, cold/warm separation, p50/p95);
its numbers are not CP04 latency evidence. The ≤300 ms p95 target is assessed only on the real
PostgreSQL/pgvector target, which reports BLOCKED when absent.
"""

from __future__ import annotations

import statistics
import time

import pytest

from tests.layer3_storage.support.vector_index_support import (
    Pipeline,
    build_pipeline,
    postgres_url,
    synthetic_documents,
)

REPETITIONS = 5
TOPICS = ("hoàn tiền", "đổi cỡ", "giao hàng", "thu hộ COD", "bảo hành", "khiếu nại")
QUERIES = tuple(f"{TOPICS[index % len(TOPICS)]} khách số {index}" for index in range(26))


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(fraction * (len(ordered) - 1))))
    return ordered[index]


def measure(pipeline: Pipeline, mode: str) -> dict[str, float]:
    visibility = pipeline.current("manifest-1", 1, 1)
    prepared = [
        pipeline.dense_query(text) if mode == "DENSE" else pipeline.lexical_query(text)
        for text in QUERIES
    ]
    cold: list[float] = []
    warm: list[float] = []
    for repetition in range(REPETITIONS):
        for query in prepared:
            started = time.perf_counter()
            response = pipeline.search(query, visibility, limit=10)
            elapsed = (time.perf_counter() - started) * 1000
            assert response.status == "OK"
            (cold if repetition == 0 else warm).append(elapsed)
    return {
        "cold_p50_ms": statistics.median(cold),
        "cold_p95_ms": _percentile(cold, 0.95),
        "warm_p50_ms": statistics.median(warm),
        "warm_p95_ms": _percentile(warm, 0.95),
        "samples": float(len(cold) + len(warm)),
    }


@pytest.fixture(scope="module")
def corpus() -> Pipeline:
    pipeline = build_pipeline(synthetic_documents(391))
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


@pytest.mark.performance
@pytest.mark.parametrize("mode", ["LEXICAL", "DENSE"])
def test_local_harness_separates_cold_and_warm_runs(corpus: Pipeline, mode: str) -> None:
    result = measure(corpus, mode)
    assert result["samples"] == 26 * REPETITIONS
    assert result["warm_p50_ms"] > 0 and result["cold_p95_ms"] > 0
    print(f"\nLOCAL-NON-EVIDENCE {mode}: {result}")


@pytest.mark.performance
def test_real_target_top10_p95_against_300ms() -> None:
    if postgres_url() is None:
        pytest.skip("BLOCKED: p95 <= 300 ms is assessed only on PostgreSQL/pgvector (CP04)")
    pytest.skip("BLOCKED: locked real corpus fixture is not available in this workspace")
