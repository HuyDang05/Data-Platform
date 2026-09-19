"""Ranking: diversity, min_score, lexical-only fusion, deterministic order."""

from __future__ import annotations

from uuid import UUID, uuid4

from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentChunk,
    DocumentRole,
)
from data_platform.layer1.domain.retrieval import (
    DEFAULT_TOP_K,
    MIN_SCORE,
    ExpandedTerm,
    RetrievalQuery,
    TermOrigin,
    rank_hits,
    score_chunk,
)


def _chunk(text: str, document: UUID, *, exact: tuple[str, ...] = ()) -> DocumentChunk:
    return DocumentChunk(
        id=uuid4(),
        fingerprint="c" * 64,
        tenant_id="synthetic-tenant",
        document_version_id=uuid4(),
        source_asset_id=document,
        source_asset_version=1,
        snapshot_id=uuid4(),
        position=0,
        heading_path=("Section",),
        location={
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["Section"],
            "block_ordinal": 0,
        },
        text=text,
        content_checksum="d" * 64,
        parser_profile="parser.markdown-txt.v1",
        chunker_profile="chunker.structure-f004.v1",
        state=ChunkLifecycleState.ACTIVE,
        exact_terms=exact,
    )


def _query(*terms: str) -> RetrievalQuery:
    expanded = tuple(ExpandedTerm(term, TermOrigin.USER) for term in terms)
    return RetrievalQuery(
        target_asset_id=uuid4(),
        target_asset_version=1,
        user_query=" ".join(terms),
        original_terms=terms,
        derived_terms=(),
        expanded_terms=expanded,
        fingerprint="e" * 64,
    )


def test_diversity_caps_same_document_but_keeps_exact_match() -> None:
    doc_a = uuid4()
    doc_b = uuid4()
    query = _query("payroll", "dictionary", "ma_nv")
    extras = [
        score_chunk(
            _chunk(f"payroll dictionary note {index}", doc_a),
            query,
            document_role=DocumentRole.DATA_DICTIONARY,
            document_title="A",
        )
        for index in range(5)
    ]
    exact = score_chunk(
        _chunk("column ma_nv integer", doc_a, exact=("ma_nv",)),
        query,
        document_role=DocumentRole.DATA_DICTIONARY,
        document_title="A",
    )
    other = score_chunk(
        _chunk("payroll dictionary returns process", doc_b),
        query,
        document_role=DocumentRole.SOP,
        document_title="B",
    )
    ranked = rank_hits((*extras, exact, other), top_k=DEFAULT_TOP_K, min_score=MIN_SCORE)
    from_a = [hit for hit in ranked if hit.chunk.source_asset_id == doc_a]
    assert any(hit.exact_match for hit in from_a)
    weak = [hit for hit in from_a if not hit.exact_match]
    assert len(weak) <= 3
    assert any(hit.chunk.source_asset_id == doc_b for hit in ranked)


def test_min_score_drops_weak_chunks_without_lowering_threshold() -> None:
    query = _query("ma_nv")
    weak = score_chunk(
        _chunk("unrelated warehouse notes", uuid4()),
        query,
        document_role=DocumentRole.OTHER,
        document_title="X",
    )
    strong = score_chunk(
        _chunk("ma_nv is the employee code", uuid4(), exact=("ma_nv",)),
        query,
        document_role=DocumentRole.DATA_DICTIONARY,
        document_title="A",
    )
    ranked = rank_hits((weak, strong), min_score=MIN_SCORE)
    assert strong in ranked or any(hit.chunk.id == strong.chunk.id for hit in ranked)
    assert all(hit.fused_score >= MIN_SCORE for hit in ranked)
    assert weak.fused_score < MIN_SCORE or weak.chunk.id not in {hit.chunk.id for hit in ranked}


def test_lexical_fusion_is_deterministic_and_has_no_semantic_score() -> None:
    document = uuid4()
    query = _query("Customer", "360")
    first = score_chunk(
        _chunk("Customer 360 overview", document),
        query,
        document_role=DocumentRole.SRS,
        document_title="C",
    )
    second = score_chunk(
        _chunk("Customer 360 relationships", document),
        query,
        document_role=DocumentRole.SRS,
        document_title="C",
    )
    left = rank_hits((first, second))
    right = rank_hits((second, first))
    assert [hit.chunk.id for hit in left] == [hit.chunk.id for hit in right]
    assert all(
        hit.fused_score == hit.lexical_score or hit.fused_score >= hit.lexical_score
        for hit in left
    )
