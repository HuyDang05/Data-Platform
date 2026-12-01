from dataclasses import replace

from data_platform.layer4_access.m04_semantic_retriever.domain.fusion import reciprocal_rank_fuse
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import make_candidate


def _quality(ids: list[str], relevant: set[str]) -> tuple[float, float, float]:
    first_rank = next((rank for rank, value in enumerate(ids, 1) if value in relevant), None)
    return (
        float(ids[0] in relevant),
        float(any(value in relevant for value in ids[:5])),
        0.0 if first_rank is None else 1.0 / first_rank,
    )


def test_locked_synthetic_a_b_c_records_ids_and_rank_differences() -> None:
    lexical = tuple(
        replace(make_candidate(Modality.LEXICAL, chunk_id=f"chunk-{index}"), rank=index)
        for index in range(1, 6)
    )
    dense = tuple(
        replace(make_candidate(Modality.DENSE, chunk_id=f"chunk-{index}"), rank=rank)
        for rank, index in enumerate((2, 1, 6, 4, 3), 1)
    )
    hybrid = reciprocal_rank_fuse(lexical, dense, top_k=5)
    lexical_ids = [item.identity.chunk_id for item in lexical]
    dense_ids = [item.identity.chunk_id for item in dense]
    hybrid_ids = [item.identity.chunk_id for item in hybrid]
    relevant = {"chunk-1", "chunk-4"}
    synthetic_approximate_ids = ["chunk-2", "chunk-1", "chunk-4", "chunk-6"]
    exact_relevant = set(hybrid_ids) & relevant
    approximate_recall = len(set(synthetic_approximate_ids) & exact_relevant) / len(exact_relevant)
    report = {
        "lexical_ids": lexical_ids,
        "dense_ids": dense_ids,
        "hybrid_ids": hybrid_ids,
        "rank_diff_chunk_1": dense_ids.index("chunk-1") - lexical_ids.index("chunk-1"),
        "lexical_r_at_1_r_at_5_mrr": _quality(lexical_ids, relevant),
        "dense_r_at_1_r_at_5_mrr": _quality(dense_ids, relevant),
        "hybrid_r_at_1_r_at_5_mrr": _quality(hybrid_ids, relevant),
        "exact_vs_synthetic_approximate_recall": approximate_recall,
        "evidence_class": "SYNTHETIC_LOCAL_CANDIDATE",
    }
    assert report["lexical_ids"] != report["dense_ids"]
    assert report["hybrid_ids"]
    assert report["hybrid_r_at_1_r_at_5_mrr"] == (1.0, 1.0, 1.0)
    assert report["exact_vs_synthetic_approximate_recall"] == 1.0
    assert report["evidence_class"] != "REAL_PARITY"
