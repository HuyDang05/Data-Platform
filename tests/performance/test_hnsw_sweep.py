"""Measure the production HNSW executor against the production exact executor.

This fixed synthetic corpus measures algorithm parity, not semantic retrieval quality.
"""

import json
import os
import statistics
import time
from pathlib import Path

import pytest
from tests.layer3_storage.support.vector_index_support import (
    build_pipeline,
    postgres_sessions,
    postgres_url,
    synthetic_documents,
)
from tests.reporting.catalog import write_csv
from tests.support.metrics import latency_ms

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.capabilities import (
    probe_capabilities,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.dense_exact import (
    SqlExactDenseSearch,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.dense_hnsw import (
    SqlHnswDenseSearch,
)
from data_platform.layer3_storage.m02_vector_index.ports import SearchScope

pytestmark = [
    pytest.mark.performance,
    pytest.mark.timeout(300),
    pytest.mark.tc("TC-L3-008", "TC-QUAL-004"),
    pytest.mark.req("NFR-06"),
]


def test_hnsw_ef_search_sweep_against_exact_top10() -> None:
    if postgres_url() is None:
        pytest.skip("BLOCKED: disposable pgvector is required")
    sessions = postgres_sessions()
    capabilities = probe_capabilities(sessions.kw["bind"])
    if not capabilities.hnsw_cosine:
        pytest.skip("BLOCKED: target lacks HNSW cosine")
    pipeline = build_pipeline(synthetic_documents(120), sessions=sessions)
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    scope = SearchScope(
        "org-a",
        "manifest-1",
        1,
        ("CURRENT",),
        pipeline.dense_profile,
        10,
        ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"),
    )
    queries = [
        pipeline.dense_query(f"customer case {index} refund delivery") for index in range(26)
    ]
    oracle = []
    for query in queries:
        with sessions() as session:
            result = SqlExactDenseSearch(session).search(scope, query.values)
        assert len(result.hits) == 10, "Corpus must supply an exact top ten"
        oracle.append({hit.chunk_id for hit in result.hits})
    output = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    raw, summaries, all_repetitions = [], [], []
    for ef_search in (40, 100, 200):
        repetitions = []
        for repetition in (1, 2, 3):
            # Twenty warm-up queries, excluded from all measured samples.
            for index in range(20):
                with sessions() as session:
                    SqlHnswDenseSearch(
                        session, ef_search=ef_search, strict_iterative=capabilities.iterative_scan
                    ).search(scope, queries[index % len(queries)].values)
            recalls, elapsed = [], []
            for index, query in enumerate(queries):
                with sessions() as session:
                    started = time.perf_counter_ns()
                    actual = SqlHnswDenseSearch(
                        session, ef_search=ef_search, strict_iterative=capabilities.iterative_scan
                    ).search(scope, query.values)
                    duration = (time.perf_counter_ns() - started) / 1e6
                found = {hit.chunk_id for hit in actual.hits}
                recall = len(found & oracle[index]) / 10
                recalls.append(recall)
                elapsed.append(duration)
                raw.append(
                    dict(
                        ef_search=ef_search,
                        repetition=repetition,
                        query_id=index,
                        recall_at_10=recall,
                        duration_ms=duration,
                        exact_ids=json.dumps(sorted(oracle[index])),
                        actual_ids=json.dumps(sorted(found)),
                    )
                )
            repetitions.append(
                dict(
                    ef_search=ef_search,
                    repetition=repetition,
                    recall_at_10=statistics.mean(recalls),
                    **latency_ms(elapsed),
                )
            )
            write_csv(output / "hnsw_samples.csv", raw)
        summaries.append(
            dict(
                ef_search=ef_search,
                recall_at_10=statistics.median(r["recall_at_10"] for r in repetitions),
                p95=statistics.median(r["p95"] for r in repetitions),
                queries=26,
                repetitions=3,
                corpus="synthetic-120-documents",
                executor="SqlHnswDenseSearch",
                physical_index_use="NOT_VERIFIED",
            )
        )
        all_repetitions.extend(repetitions)
        write_csv(output / "hnsw_repetitions.csv", all_repetitions)
        write_csv(output / "hnsw.csv", summaries)
    # A result below 0.99 is reported, and must leave the production AUTO gate closed.
    for row in summaries:
        state = capabilities.state(hnsw_parity_gate_passed=row["recall_at_10"] >= 0.99)
        if row["recall_at_10"] < 0.99:
            assert state.selected_dense_mode("AUTO") == "EXACT"
