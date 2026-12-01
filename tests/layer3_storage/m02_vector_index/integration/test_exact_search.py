"""Exact dense and lexical ranking/filtering against deterministic fixtures.

The SQLite twin reproduces predicates and ranking; the real-target lane runs the same corpus on
PostgreSQL/pgvector (``<=>``) and reports BLOCKED when no disposable target is configured.
"""

from __future__ import annotations

import pytest

from data_platform.layer3_storage.m02_vector_index.public.v1 import SearchFilterV1
from tests.layer3_storage.support.vector_index_support import (
    Pipeline,
    build_pipeline,
    postgres_sessions,
    postgres_url,
    synthetic_documents,
)

QUERIES = ("hoàn tiền", "giao hàng", "thu hộ COD", "bảo hành kho 3", "khiếu nại khách số 5")


@pytest.fixture(scope="module")
def pipeline() -> Pipeline:
    pipeline = build_pipeline(synthetic_documents(30))
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


@pytest.mark.integration
@pytest.mark.parametrize("document_type", ["POLICY", "CASE_NOTE", "FAQ"])
def test_filters_are_applied_before_top_k(pipeline: Pipeline, document_type: str) -> None:
    visibility = pipeline.current("manifest-1", 1, 1)
    for query in (pipeline.dense_query("hoàn tiền"), pipeline.lexical_query("hoàn tiền")):
        filtered = pipeline.search(
            query, visibility, filters=SearchFilterV1(document_types=(document_type,)), limit=5
        )
        assert filtered.status == "OK"
        assert {hit.document_type for hit in filtered.hits} <= {document_type}
        assert len(filtered.hits) == min(5, filtered.eligible_count or 0)


@pytest.mark.integration
def test_asset_filter_returns_every_eligible_hit(pipeline: Pipeline) -> None:
    assets = ("asset-0001", "asset-0017", "asset-0029")
    response = pipeline.search(
        pipeline.dense_query("giao hàng"),
        pipeline.current("manifest-1", 1, 1),
        filters=SearchFilterV1(asset_ids=assets),
        limit=10,
    )
    assert sorted(hit.asset_id for hit in response.hits) == sorted(assets)
    assert response.eligible_count == 3


@pytest.mark.integration
def test_real_pgvector_exact_cosine_matches_the_oracle(pipeline: Pipeline) -> None:
    if postgres_url() is None:
        pytest.skip("BLOCKED: no disposable PostgreSQL/pgvector target (CP00)")
    real = build_pipeline(synthetic_documents(30), sessions=postgres_sessions())
    real.materialize("manifest-1", 1)
    real.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    for text in QUERIES:
        for make in ("dense_query", "lexical_query"):
            expected = pipeline.search(
                getattr(pipeline, make)(text), pipeline.current("manifest-1", 1, 1)
            )
            actual = real.search(getattr(real, make)(text), real.current("manifest-1", 1, 1))
            assert [hit.chunk_id for hit in actual.hits] == [hit.chunk_id for hit in expected.hits]
            assert all(
                abs(a.score - b.score) <= 1e-5
                for a, b in zip(actual.hits, expected.hits, strict=True)
            )
