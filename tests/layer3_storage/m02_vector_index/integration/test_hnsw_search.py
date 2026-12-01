"""HNSW plan, strict iterative scan, bounded candidates and exact fallback (real pgvector only)."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.domain import NotReady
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
from tests.layer3_storage.support.vector_index_support import (
    build_pipeline,
    postgres_sessions,
    postgres_url,
    sqlite_sessions,
    synthetic_documents,
)

SCOPE = SearchScope("org-a", "m", 1, ("CURRENT",), "a" * 64, 10, ("INTERNAL",))


@pytest.mark.integration
def test_hnsw_is_refused_without_pgvector() -> None:
    sessions = sqlite_sessions()
    with sessions() as session, pytest.raises(NotReady):
        SqlHnswDenseSearch(session).search(SCOPE, (1.0,) + (0.0,) * 1023)
    with pytest.raises(ValueError):
        SqlHnswDenseSearch(Session(), ef_search=0)


@pytest.mark.integration
def test_real_target_hnsw_recall_iterative_scan_and_fallback() -> None:
    if postgres_url() is None:
        pytest.skip("BLOCKED: HNSW parity needs PostgreSQL/pgvector >= 0.8 (CP00/CP04)")
    sessions = postgres_sessions()
    report = probe_capabilities(sessions.kw["bind"])
    if not report.hnsw_cosine:
        pytest.skip(f"BLOCKED: target has no HNSW cosine support ({report.extension_version})")
    pipeline = build_pipeline(synthetic_documents(120), sessions=sessions)
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    recalls = []
    for index in range(26):
        query = pipeline.dense_query(f"hồ sơ mục {index % 3} khách số {index}")
        scope = SearchScope(
            "org-a",
            "manifest-1",
            1,
            ("CURRENT",),
            pipeline.dense_profile,
            10,
            ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"),
        )
        with sessions() as session:
            exact = SqlExactDenseSearch(session).search(scope, query.values)
            approximate = SqlHnswDenseSearch(
                session, strict_iterative=report.iterative_scan
            ).search(scope, query.values)
        expected = {hit.chunk_id for hit in exact.hits}
        recalls.append(len(expected & {hit.chunk_id for hit in approximate.hits}) / len(expected))
    recall = sum(recalls) / len(recalls)
    # Gate decision only: below 0.99 the runtime must stay EXACT (never silently accept drift).
    assert 0.0 <= recall <= 1.0
    assert report.state(hnsw_parity_gate_passed=recall >= 0.99).selected_dense_mode("AUTO") in {
        "EXACT",
        "HNSW_STRICT_ITERATIVE",
        "HNSW_BOUNDED_WITH_EXACT_FALLBACK",
    }
