"""L3-M02 serving-profile catalog + L2-M07 V2 query preparation over one materialized corpus.

The real M07 owner prepares the query in the exact space L3-M02 serves (lexical vocabulary /
dense encoder fingerprint); L3-M02 discloses which profiles serve a visible manifest.
"""

from __future__ import annotations

from typing import Any

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    QueryPreparationError,
    QueryPreparationRequestV2,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    AuthorizationContextV1,
    ChunkContentKeyV1,
    ChunkContentRequestV1,
    LexicalQueryV1,
    QueryTermWeightV1,
    ServingProfilesRequestV1,
    ServingProfilesResultV1,
    ServingProfileV1,
)
from tests.layer3_storage.support.vector_index_support import (
    ORG,
    SCOPE,
    Pipeline,
    build_pipeline,
    synthetic_documents,
)

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def pipeline() -> Pipeline:
    pipeline = build_pipeline(synthetic_documents(20))
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


def _describe(
    pipeline: Pipeline, *, roles: tuple[str, ...] = ("retrieval-reader",), **kw: Any
) -> ServingProfilesResultV1:
    visibility = kw.pop("visibility", None) or pipeline.current("manifest-1", 1, 1)
    return pipeline.vector.search.describe(
        ServingProfilesRequestV1(
            organization_id=ORG,
            correlation_id="corr:profiles",
            authorization=AuthorizationContextV1(
                principal_id="layer4",
                roles=roles,
                data_scopes=(SCOPE,),
                purpose_code="RETRIEVAL",
                policy_version="1",
            ),
            visibility=visibility,
        )
    )


def _lexical_profile(pipeline: Pipeline) -> ServingProfileV1:
    result = _describe(pipeline)
    return next(item for item in result.profiles if item.kind == "LEXICAL")


def test_catalog_lists_the_profiles_serving_the_visible_manifest(pipeline: Pipeline) -> None:
    result = _describe(pipeline)
    assert result.status == "OK" and result.error is None
    by_kind = {item.kind: item for item in result.profiles}
    assert by_kind["LEXICAL"].profile_root == pipeline.lexical_profile
    assert by_kind["DENSE"].profile_root == pipeline.dense_profile
    assert by_kind["LEXICAL"].analyzer_root and by_kind["LEXICAL"].vocabulary_root
    assert by_kind["DENSE"].model_id and by_kind["DENSE"].dimension == 1024
    assert all(item.vector_count >= 1 for item in result.profiles)


def test_catalog_authorizes_and_pins_like_search(pipeline: Pipeline) -> None:
    denied = _describe(pipeline, roles=("guest",))
    assert denied.status == "DENIED" and not denied.profiles
    assert denied.error is not None and denied.error.code == "L3-M02-FORBIDDEN"
    stale = _describe(pipeline, visibility=pipeline.current("manifest-1", 1, 7))
    assert stale.status == "DENIED"
    assert stale.error is not None and stale.error.code == "L3-M02-VISIBILITY-MISMATCH"


def test_owner_lexical_preparation_matches_the_served_vocabulary(pipeline: Pipeline) -> None:
    profile = _lexical_profile(pipeline)
    prepared = pipeline.run.runtime.query_preparation.prepare(
        QueryPreparationRequestV2(
            organization_id=ORG,
            correlation_id="corr:prep",
            modality="LEXICAL",
            text="hoàn tiền",
            expected_profile_root=profile.profile_root,
            expected_analyzer_root=profile.analyzer_root,
            expected_vocabulary_root=profile.vocabulary_root,
        )
    )
    assert prepared.status == "PREPARED" and prepared.matched_term_count >= 1
    reference = pipeline.lexical_query("hoàn tiền")
    assert prepared.vocabulary_root == reference.vocabulary_root
    assert [(item.term_id, item.weight) for item in prepared.weights] == [
        (item.term_id, item.weight) for item in reference.weights
    ]
    response = pipeline.search(
        LexicalQueryV1(
            vocabulary_root=str(prepared.vocabulary_root),
            weights=tuple(
                QueryTermWeightV1(term_id=item.term_id, weight=item.weight)
                for item in prepared.weights
            ),
            query_checksum="a" * 64,
        ),
        pipeline.current("manifest-1", 1, 1),
    )
    assert response.status == "OK" and response.hits


def test_unknown_words_are_no_known_terms_and_wrong_roots_are_refused(pipeline: Pipeline) -> None:
    profile = _lexical_profile(pipeline)
    port = pipeline.run.runtime.query_preparation
    request = {
        "organization_id": ORG,
        "correlation_id": "corr:prep",
        "modality": "LEXICAL",
        "text": "zzqx wkpl",
        "expected_profile_root": profile.profile_root,
        "expected_analyzer_root": profile.analyzer_root,
        "expected_vocabulary_root": profile.vocabulary_root,
    }
    empty = port.prepare(QueryPreparationRequestV2(**request))
    assert empty.status == "NO_KNOWN_TERMS" and not empty.weights
    with pytest.raises(QueryPreparationError) as error:
        port.prepare(QueryPreparationRequestV2(**{**request, "expected_vocabulary_root": "f" * 64}))
    assert error.value.code == "L2-M07-QUERY-PROFILE-MISMATCH"
    with pytest.raises(QueryPreparationError) as missing:
        port.prepare(QueryPreparationRequestV2(**{**request, "expected_profile_root": "e" * 64}))
    assert missing.value.code == "L2-M07-QUERY-PROFILE-NOT-FOUND"


def test_owner_dense_preparation_uses_the_served_encoder(pipeline: Pipeline) -> None:
    port = pipeline.run.runtime.query_preparation
    assert port.dense_profile_root() == pipeline.dense_profile
    prepared = port.prepare(
        QueryPreparationRequestV2(
            organization_id=ORG,
            correlation_id="corr:prep",
            modality="DENSE",
            text="giao hàng",
            expected_profile_root=pipeline.dense_profile,
        )
    )
    assert len(prepared.values) == 1024
    expected = pipeline.dense_query("giao hàng").values
    assert max(abs(a - b) for a, b in zip(prepared.values, expected, strict=True)) < 1e-6
    with pytest.raises(QueryPreparationError) as error:
        port.prepare(
            QueryPreparationRequestV2(
                organization_id=ORG,
                correlation_id="corr:prep",
                modality="DENSE",
                text="giao hàng",
                expected_profile_root="d" * 64,
            )
        )
    assert error.value.code == "L2-M07-QUERY-PROFILE-MISMATCH"


def _content(pipeline: Pipeline, chunks: tuple[ChunkContentKeyV1, ...], **kw: Any) -> Any:
    roles = kw.pop("roles", ("retrieval-reader",))
    return pipeline.vector.search.read_content(
        ChunkContentRequestV1(
            organization_id=ORG,
            correlation_id="corr:content",
            authorization=AuthorizationContextV1(
                principal_id="layer4",
                roles=roles,
                data_scopes=(SCOPE, "pii"),
                purpose_code="RETRIEVAL",
                policy_version="1",
            ),
            visibility=pipeline.current("manifest-1", 1, 1),
            chunks=chunks,
            **kw,
        )
    )


def test_content_returns_only_quotable_source_spans_of_the_exact_hit(pipeline: Pipeline) -> None:
    hits = pipeline.search(
        pipeline.lexical_query("hoàn tiền"), pipeline.current("manifest-1", 1, 1)
    ).hits
    keys = tuple(
        ChunkContentKeyV1(
            chunk_id=hit.chunk_id,
            chunk_version=hit.chunk_version,
            citation_checksum=hit.citation.citation_checksum,
        )
        for hit in hits[:3]
    )
    result = _content(pipeline, keys)
    assert result.status == "OK" and len(result.items) == len(keys) and not result.unavailable
    for item in result.items:
        assert item.segments
        assert {segment.kind for segment in item.segments} <= {"SOURCE", "MASK_TOKEN"}
        assert all(segment.source_span_ref for segment in item.segments)
    stale = ChunkContentKeyV1(
        chunk_id=keys[0].chunk_id, chunk_version=keys[0].chunk_version, citation_checksum="0" * 64
    )
    mixed = _content(pipeline, (stale, keys[1]))
    assert [item.chunk_id for item in mixed.items] == [keys[1].chunk_id]
    assert mixed.unavailable == (stale,)
    short = _content(pipeline, keys[:1], max_code_points_per_chunk=10)
    assert sum(len(s.text) for s in short.items[0].segments) <= 10 and short.items[0].truncated
    denied = _content(pipeline, keys[:1], roles=("guest",))
    assert denied.status == "DENIED" and not denied.items
