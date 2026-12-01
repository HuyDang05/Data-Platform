from __future__ import annotations

from pathlib import Path

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.public.v1.pipeline import (
    ChunkSearchRequestV1,
)
from tests.layer3_storage.support.vector_index_support import ORG, Pipeline, build_pipeline

QUERIES = ("tiền thu hộ COD", "đổi cỡ", "hoàn tiền đơn hàng lỗi", "QH-ORD-2026-000097", "giao hàng")


@pytest.fixture(scope="module")
def pipeline() -> Pipeline:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


@pytest.mark.unit
@pytest.mark.parametrize("text", QUERIES)
def test_lexical_ranking_equals_m07_evaluation_scores(pipeline: Pipeline, text: str) -> None:
    response = pipeline.search(pipeline.lexical_query(text), pipeline.current("manifest-1", 1, 1))
    oracle = pipeline.run.runtime.search(
        ChunkSearchRequestV1(organization_id=ORG, query=text, mode="LEXICAL", limit=10)
    )
    assert response.status == "OK"
    assert [(hit.chunk_id, round(hit.score, 6)) for hit in response.hits] == [
        (hit.chunk_id, hit.score) for hit in oracle.hits
    ]


@pytest.mark.unit
def test_ties_break_by_chunk_id_and_a_b_are_independent(pipeline: Pipeline) -> None:
    lexical = pipeline.search(pipeline.lexical_query("hồ sơ"), pipeline.current("manifest-1", 1, 1))
    dense = pipeline.search(pipeline.dense_query("hồ sơ"), pipeline.current("manifest-1", 1, 1))
    assert lexical.mode == "LEXICAL" and dense.mode == "DENSE"
    ordered = [(-hit.score, hit.chunk_id) for hit in lexical.hits]
    assert ordered == sorted(ordered)
    assert all(hit.profile_root == pipeline.lexical_profile for hit in lexical.hits)
    assert all(hit.profile_root == pipeline.dense_profile for hit in dense.hits)


@pytest.mark.unit
def test_m02_contains_no_hybrid_or_rrf_behavior() -> None:
    code = " ".join(
        path.read_text(encoding="utf-8").lower()
        for path in Path("src/data_platform/layer3_storage/m02_vector_index").rglob("*.py")
    )
    for token in ("rrf_k", "reciprocal", "1.0 / (", "fused", '"hybrid"'):
        assert token not in code, token
