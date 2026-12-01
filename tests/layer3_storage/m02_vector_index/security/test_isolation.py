"""Cross-tenant, wrong-reference, unauthorized history, role, classification and non-disclosure."""

from __future__ import annotations

import pytest

from data_platform.layer3_storage.m02_vector_index.public.v1 import SearchFilterV1
from tests.layer3_storage.support.vector_index_support import (
    FakeM04Client,
    Pipeline,
    all_pages,
    build_pipeline,
)


@pytest.fixture(scope="module")
def pipeline() -> Pipeline:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


@pytest.mark.security
def test_cross_tenant_search_returns_nothing_and_reveals_nothing(pipeline: Pipeline) -> None:
    visibility = pipeline.current("manifest-1", 1, 1)
    response = pipeline.search(
        pipeline.dense_query("hoàn tiền"), visibility, organization_id="org-b"
    )
    assert response.status == "DENIED" and response.hits == ()
    assert response.error.code == "L3-M02-VISIBILITY-MISMATCH"


@pytest.mark.security
def test_denials_share_one_safe_shape_without_existence_leakage(pipeline: Pipeline) -> None:
    query = pipeline.dense_query("hoàn tiền")
    missing_scope = pipeline.search(query, pipeline.current("manifest-1", 1, 1), scopes=("other",))
    wrong_role = pipeline.search(query, pipeline.current("manifest-1", 1, 1), roles=("guest",))
    history = pipeline.search(query, pipeline.pinned("manifest-1", 1))
    unknown = pipeline.search(query, pipeline.pinned("manifest-404", 9), roles=("vector-auditor",))
    for response in (missing_scope, wrong_role, history):
        assert response.status == "DENIED" and response.hits == ()
        assert response.error.code == "L3-M02-FORBIDDEN"
        assert response.error.safe_message == "vector search rejected"
    assert unknown.error.safe_message == "vector search rejected" and unknown.hits == ()


@pytest.mark.security
def test_restricted_classification_is_filtered_inside_the_store(pipeline: Pipeline) -> None:
    from sqlalchemy import update

    from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
        CHUNK_VERSIONS,
    )

    with pipeline.sessions() as session:
        session.execute(update(CHUNK_VERSIONS).values(classification="RESTRICTED"))
        session.commit()
    try:
        visibility = pipeline.current("manifest-1", 1, 1)
        query = pipeline.dense_query("hoàn tiền")
        plain = pipeline.search(query, visibility, scopes=("scope:file-corpus",))
        assert plain.status == "OK" and plain.hits == () and plain.eligible_count == 0
        sensitive = pipeline.search(query, visibility)
        assert sensitive.hits and {hit.classification for hit in sensitive.hits} == {"RESTRICTED"}
        narrowed = pipeline.search(
            query, visibility, filters=SearchFilterV1(classifications=("PUBLIC",))
        )
        assert narrowed.hits == ()
    finally:
        with pipeline.sessions() as session:
            session.execute(update(CHUNK_VERSIONS).values(classification="INTERNAL"))
            session.commit()


@pytest.mark.security
def test_unverified_reference_or_foreign_receipt_tenant_fails_closed() -> None:
    m04 = FakeM04Client()
    pipeline = build_pipeline(m04=m04)
    task = pipeline.tasks("manifest-1", 1)[0]
    page = next(all_pages(pipeline, task))
    m04.reject_references = frozenset(page.items[0].evidence_reference_ids[:1])
    result = pipeline.vector.write.write(page)
    assert result.status == "FAILED" and result.error.code == "L3-M02-REFERENCE-GAP"
    m04.reject_references = frozenset()
    m04.organization_id = "org-b"
    original = m04.validate_references
    m04.validate_references = lambda **kw: {**original(**kw), "organization_id": "org-b"}  # type: ignore[method-assign]
    foreign = pipeline.vector.write.write(page)
    assert foreign.status == "FAILED" and foreign.error.code == "L3-M02-TENANT-MISMATCH"
