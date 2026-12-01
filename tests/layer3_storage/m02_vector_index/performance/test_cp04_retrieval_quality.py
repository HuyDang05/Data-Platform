"""26-query A/B parity with the M07 evaluation search, consumer-only C (RRF k=60) and HNSW gate.

Local lane: synthetic 391-chunk corpus on the SQLite twin, compared with M07's own A/B/C search.
The locked real 26-query ground truth (A R@1≈0.85, B≈0.62, C≈0.85, C R@5=1.00) and HNSW
Recall@10 need the real corpus and PostgreSQL/pgvector; that lane reports BLOCKED.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.public.v1.pipeline import (
    ChunkSearchRequestV1,
)
from tests.layer3_storage.support.vector_index_support import (
    ORG,
    Pipeline,
    build_pipeline,
    postgres_url,
    synthetic_documents,
)

TOPICS = ("hoàn tiền", "đổi cỡ", "giao hàng", "thu hộ COD", "bảo hành", "khiếu nại")
QUERIES = tuple(
    f"{TOPICS[index % len(TOPICS)]} khách số {index % 37} kho {index % 11}" for index in range(26)
)
SCORE_TOLERANCE = 1e-5
RRF_K = 60  # consumer-side constant; M02 itself never fuses


def _rrf(*rankings: list[str]) -> list[str]:
    fused: dict[str, float] = {}
    for ranking in rankings:
        for position, chunk in enumerate(ranking, start=1):
            fused[chunk] = fused.get(chunk, 0.0) + 1.0 / (RRF_K + position)
    return [chunk for chunk, _ in sorted(fused.items(), key=lambda item: (-item[1], item[0]))]


@pytest.fixture(scope="module")
def corpus() -> Pipeline:
    pipeline = build_pipeline(synthetic_documents(391))
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


@pytest.mark.performance
def test_a_b_parity_with_m07_and_consumer_owned_c(corpus: Pipeline, tmp_path: Path) -> None:
    visibility = corpus.current("manifest-1", 1, 1)
    report = []
    for query_id, text in enumerate(QUERIES, start=1):
        a = corpus.search(corpus.lexical_query(text), visibility, limit=50)
        b = corpus.search(corpus.dense_query(text), visibility, limit=50)
        m07_a = corpus.run.runtime.search(
            ChunkSearchRequestV1(organization_id=ORG, query=text, mode="LEXICAL", limit=50)
        )
        m07_b = corpus.run.runtime.search(
            ChunkSearchRequestV1(organization_id=ORG, query=text, mode="DENSE", limit=50)
        )
        m07_c = corpus.run.runtime.search(
            ChunkSearchRequestV1(organization_id=ORG, query=text, mode="HYBRID", limit=10)
        )
        assert [hit.chunk_id for hit in a.hits] == [hit.chunk_id for hit in m07_a.hits]
        assert all(
            abs(mine.score - owner.score) <= SCORE_TOLERANCE
            for mine, owner in zip(a.hits, m07_a.hits, strict=True)
        )
        assert [hit.chunk_id for hit in b.hits][:10] == [hit.chunk_id for hit in m07_b.hits][:10]
        b_diff = max(
            (
                abs(mine.score - owner.score)
                for mine, owner in zip(b.hits, m07_b.hits, strict=False)
            ),
            default=0.0,
        )
        assert b_diff <= SCORE_TOLERANCE
        c = _rrf([hit.chunk_id for hit in a.hits], [hit.chunk_id for hit in b.hits])[:10]
        assert c == [hit.chunk_id for hit in m07_c.hits]
        report.append(
            {"query": query_id, "a_top": len(a.hits), "b_top": len(b.hits), "b_score_diff": b_diff}
        )
    (tmp_path / "cp04-local-parity.json").write_text(json.dumps(report), encoding="utf-8")
    assert len(report) == 26


@pytest.mark.performance
def test_locked_real_corpus_baseline_and_hnsw_recall() -> None:
    if postgres_url() is None:
        pytest.skip(
            "BLOCKED: locked 391-chunk/26-query ground truth + PostgreSQL/pgvector HNSW (CP04)"
        )
    pytest.skip("BLOCKED: locked real corpus fixture is not available in this workspace")
