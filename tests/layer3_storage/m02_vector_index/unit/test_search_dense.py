from __future__ import annotations

from dataclasses import dataclass

import pytest

from data_platform.layer3_storage.m02_vector_index.application import (
    SearchContext,
    SearchDense,
    needs_exact_fallback,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.audit import MemoryAuditSink
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.dense_exact import (
    SqlExactDenseSearch,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.repositories import (
    SqlVectorRepository,
)
from data_platform.layer3_storage.m02_vector_index.ports import (
    CapabilityState,
    RankedResult,
    ScoredChunk,
    SearchScope,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    AuthorizationContextV1,
    VectorSearchRequestV1,
)
from tests.layer3_storage.support.vector_index_support import SCOPE, Pipeline, build_pipeline


@dataclass
class _Approximate:
    """Stand-in for an approximate path that misses eligible rows (e.g. filtered HNSW)."""

    keep: int
    calls: int = 0

    def search(self, scope: SearchScope, query: tuple[float, ...]) -> RankedResult:
        self.calls += 1
        return RankedResult(
            tuple(ScoredChunk(f"x{index}", 1, 0.5) for index in range(self.keep)), 3, None
        )


@pytest.fixture(scope="module")
def pipeline() -> Pipeline:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


def _request(pipeline: Pipeline, limit: int = 10, path: str = "AUTO") -> VectorSearchRequestV1:
    return VectorSearchRequestV1(
        organization_id="org-a",
        correlation_id="c",
        authorization=AuthorizationContextV1(
            principal_id="p",
            roles=("retrieval-reader",),
            data_scopes=(SCOPE, "pii"),
            purpose_code="R",
            policy_version="1",
        ),
        visibility=pipeline.current("manifest-1", 1, 1),
        profile_root=pipeline.dense_profile,
        query=pipeline.dense_query("tiền thu hộ COD"),
        limit=limit,
        requested_path=path,
    )


@pytest.mark.unit
def test_exact_oracle_ranks_by_cosine_with_deterministic_ties(pipeline: Pipeline) -> None:
    response = pipeline.vector.search.search(_request(pipeline))
    scores = [hit.score for hit in response.hits]
    assert response.search_path == "EXACT" and scores == sorted(scores, reverse=True)
    assert response.eligible_count == pipeline.run.dense["vector_count"]
    query = _request(pipeline).query.values  # type: ignore[union-attr]
    expected = sorted(
        (
            (
                sum(
                    a * b
                    for a, b in zip(
                        query, pipeline.run.encoder.encode_documents([text])[0], strict=True
                    )
                ),
                cid,
            )
            for cid, text in (
                (row["chunk"]["artifact_id"], row["text"])
                for (_, _), row in pipeline.run.uow.store.collections["chunks"].items()
            )
        ),
        reverse=True,
    )
    assert response.hits[0].chunk_id == expected[0][1]


@pytest.mark.unit
def test_hnsw_gate_incomplete_top_k_falls_back_to_exact(pipeline: Pipeline) -> None:
    capability = CapabilityState("AVAILABLE", "HNSW_STRICT_ITERATIVE", hnsw_parity_gate_passed=True)
    with pipeline.sessions() as session:
        context = SearchContext(SqlVectorRepository(session), capability, MemoryAuditSink())
        approximate = _Approximate(keep=1)
        response = SearchDense(context, SqlExactDenseSearch(session), approximate).execute(
            _request(pipeline)
        )
    assert approximate.calls == 1 and response.search_path == "EXACT"
    assert len(response.hits) == pipeline.run.dense["vector_count"]
    assert needs_exact_fallback(RankedResult((), 3), 10)
    assert not needs_exact_fallback(RankedResult((ScoredChunk("a", 1, 1.0),) * 3, 3), 10)


@pytest.mark.unit
def test_parity_gate_not_passed_or_exact_request_never_uses_approximate(pipeline: Pipeline) -> None:
    for capability, path in (
        (CapabilityState("AVAILABLE", "HNSW_STRICT_ITERATIVE"), "AUTO"),
        (
            CapabilityState("AVAILABLE", "HNSW_STRICT_ITERATIVE", hnsw_parity_gate_passed=True),
            "EXACT",
        ),
    ):
        with pipeline.sessions() as session:
            approximate = _Approximate(keep=3)
            context = SearchContext(SqlVectorRepository(session), capability, MemoryAuditSink())
            response = SearchDense(context, SqlExactDenseSearch(session), approximate).execute(
                _request(pipeline, path=path)
            )
        assert approximate.calls == 0 and response.search_path == "EXACT"


@pytest.mark.unit
def test_not_ready_capability_and_profile_mismatch_fail_closed(pipeline: Pipeline) -> None:
    with pipeline.sessions() as session:
        context = SearchContext(
            SqlVectorRepository(session), CapabilityState("NOT_MIGRATED"), MemoryAuditSink()
        )
        response = SearchDense(context, SqlExactDenseSearch(session)).execute(_request(pipeline))
    assert response.status == "NOT_READY" and response.hits == ()
    wrong = _request(pipeline).model_copy(update={"profile_root": pipeline.lexical_profile})
    mismatch = pipeline.vector.search.search(wrong)
    assert mismatch.status == "DENIED" and mismatch.error.code == "L3-M02-PROFILE-MISMATCH"
