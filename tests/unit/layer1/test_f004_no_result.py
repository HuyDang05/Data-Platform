"""No-result ranking: keep min_score, do not pad top-k, 0.45 still qualifies."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.domain.document_index import DocumentRole
from data_platform.layer1.domain.retrieval import (
    MIN_SCORE,
    NO_RESULT_CODE,
    ExpandedTerm,
    LexicalHit,
    RetrievalQuery,
    RetrievalStatus,
    TermOrigin,
    decide_retrieval,
    rank_hits,
    score_chunk,
)
from unit.layer1.test_f004_ranking import _chunk, _query


def _hit(score: float, *, text: str = "unrelated notes") -> LexicalHit:
    chunk = _chunk(text, uuid4())
    return LexicalHit(
        chunk=chunk,
        lexical_score=score,
        exact_match=False,
        document_role=DocumentRole.OTHER,
        document_title="X",
        fused_score=score,
    )


def test_threshold_is_inclusive_and_never_lowered() -> None:
    boundary = _hit(MIN_SCORE, text="barely relevant")
    below = _hit(0.449, text="weak warehouse note")
    ranked = rank_hits((boundary, below), min_score=MIN_SCORE)
    assert [hit.chunk.id for hit in ranked] == [boundary.chunk.id]
    assert all(hit.fused_score >= MIN_SCORE for hit in ranked)


def test_weak_chunks_do_not_fill_top_k() -> None:
    weaks = tuple(_hit(0.1, text=f"noise {index}") for index in range(8))
    ranked = rank_hits(weaks, top_k=8, min_score=MIN_SCORE)
    assert ranked == ()
    decision = decide_retrieval(weaks, top_k=8, min_score=MIN_SCORE)
    assert decision.status is RetrievalStatus.NO_RESULT
    assert decision.error_code == NO_RESULT_CODE
    assert decision.hits == ()
    assert NO_RESULT_CODE == "CONTEXT_NOT_FOUND"


def test_gold_unknown_term_does_not_match_via_query_object() -> None:
    query = _query("warehouse_temperature_quantum_code")
    weak = score_chunk(
        _chunk("payroll dictionary ma_nv", uuid4(), exact=("ma_nv",)),
        query,
        document_role=DocumentRole.DATA_DICTIONARY,
        document_title="A",
    )
    decision = decide_retrieval((weak,), min_score=MIN_SCORE)
    assert weak.fused_score < MIN_SCORE
    assert decision.status is RetrievalStatus.NO_RESULT
    assert decision.error_code == "CONTEXT_NOT_FOUND"


def test_schema_derived_identifiers_do_not_exact_match_a_user_query() -> None:
    query = RetrievalQuery(
        target_asset_id=uuid4(),
        target_asset_version=1,
        user_query="warehouse_temperature_quantum_code",
        original_terms=("warehouse_temperature_quantum_code",),
        derived_terms=("tbl_24", "ma_nv"),
        expanded_terms=(
            ExpandedTerm("warehouse_temperature_quantum_code", TermOrigin.USER),
            ExpandedTerm("ma_nv", TermOrigin.FIELD),
        ),
        fingerprint="f" * 64,
    )
    hit = score_chunk(
        _chunk("payroll dictionary ma_nv", uuid4(), exact=("ma_nv",)),
        query,
        document_role=DocumentRole.DATA_DICTIONARY,
        document_title="A",
    )
    decision = decide_retrieval((hit,), min_score=MIN_SCORE)
    assert not hit.exact_match
    assert hit.fused_score < MIN_SCORE
    assert decision.status is RetrievalStatus.NO_RESULT
    assert decision.error_code == NO_RESULT_CODE
