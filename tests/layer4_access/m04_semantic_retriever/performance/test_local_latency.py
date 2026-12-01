from dataclasses import replace
from statistics import median
from time import perf_counter_ns

from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.fusion import reciprocal_rank_fuse
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakePreparation,
    FakeSearch,
    make_candidate,
    make_request,
)


def test_bounded_50_plus_50_rrf_returns_top_20_and_records_local_latency() -> None:
    lexical = tuple(
        replace(make_candidate(Modality.LEXICAL, chunk_id=f"chunk-{index:03}"), rank=index)
        for index in range(1, 51)
    )
    dense = tuple(
        replace(make_candidate(Modality.DENSE, chunk_id=f"chunk-{index:03}"), rank=index)
        for index in range(1, 51)
    )
    samples = []
    for _ in range(20):
        started = perf_counter_ns()
        result = reciprocal_rank_fuse(lexical, dense, top_k=20)
        samples.append((perf_counter_ns() - started) / 1_000_000)
    assert len(result) == 20
    ordered = sorted(samples)
    report = {
        "cold_ms": samples[0],
        "warm_p50_ms": median(samples[1:]),
        "warm_p95_ms": ordered[int(len(ordered) * 0.95) - 1],
        "evidence_class": "SYNTHETIC_LOCAL_CANDIDATE",
    }
    assert report["cold_ms"] < 1000
    assert report["warm_p50_ms"] < 1000
    assert report["warm_p95_ms"] < 1000


def test_local_hybrid_records_branch_latency_call_and_attempt_counts() -> None:
    search = FakeSearch()
    facade = build_semantic_retriever(
        {
            Modality.LEXICAL: FakePreparation(),
            Modality.DENSE: FakePreparation(),
        },
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        dense_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    )
    started = perf_counter_ns()
    result = facade.retrieve(make_request("HYBRID"))
    total_ms = (perf_counter_ns() - started) / 1_000_000
    report = {
        "local_total_ms": total_ms,
        "branch_call_counts": [item.search_call_count for item in result.branch_outcomes],
        "branch_attempt_counts": [item.attempt_count for item in result.branch_outcomes],
    }
    assert result.status == "SUCCEEDED"
    assert report["branch_call_counts"] == [1, 1]
    assert report["branch_attempt_counts"] == [1, 1]
    assert len(search.calls) == 2
