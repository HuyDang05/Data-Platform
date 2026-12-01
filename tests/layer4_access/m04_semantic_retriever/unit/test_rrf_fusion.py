import math
from dataclasses import replace

from data_platform.layer4_access.m04_semantic_retriever.domain.fusion import reciprocal_rank_fuse
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import make_candidate


def test_rrf_k60_merges_same_inv08_identity_once() -> None:
    result = reciprocal_rank_fuse(
        (make_candidate(Modality.LEXICAL, rank=1, score=12.0),),
        (make_candidate(Modality.DENSE, rank=1, score=0.7),),
        top_k=10,
    )
    assert len(result) == 1
    assert result[0].lexical_score == 12.0
    assert result[0].dense_score == 0.7
    assert math.isclose(result[0].fused_score or 0, 2 / 61)
    assert result[0].fusion_owner == "L4_M04_RRF_V1"


def test_single_modality_term_and_chunk_id_tie_break_are_deterministic() -> None:
    lexical = (
        make_candidate(Modality.LEXICAL, chunk_id="chunk-b"),
        replace(make_candidate(Modality.LEXICAL, chunk_id="chunk-a"), rank=2),
    )
    dense = (
        make_candidate(Modality.DENSE, chunk_id="chunk-a"),
        replace(make_candidate(Modality.DENSE, chunk_id="chunk-b"), rank=2),
    )
    result = reciprocal_rank_fuse(lexical, dense, top_k=1)
    assert [item.identity.chunk_id for item in result] == ["chunk-a"]
    assert result[0].fused_rank == 1


def test_raw_score_magnitude_does_not_change_rrf_order() -> None:
    lexical = (make_candidate(Modality.LEXICAL, score=1_000_000),)
    dense = (make_candidate(Modality.DENSE, score=-100),)
    result = reciprocal_rank_fuse(lexical, dense, top_k=10)
    assert result[0].fused_score == 2 / 61


def test_rrf_fuses_one_chunk_found_under_distinct_lexical_and_dense_profiles() -> None:
    # A lexical and a dense profile never share a root; the chunk must still fuse once.
    lexical_root, dense_root = "a" * 64, "b" * 64
    result = reciprocal_rank_fuse(
        (
            make_candidate(Modality.LEXICAL, rank=1, profile_root=lexical_root),
            make_candidate(
                Modality.LEXICAL, rank=2, chunk_id="chunk-lex", profile_root=lexical_root
            ),
        ),
        (make_candidate(Modality.DENSE, rank=1, profile_root=dense_root),),
        top_k=10,
    )
    assert [item.identity.chunk_id for item in result] == ["chunk-001", "chunk-lex"]
    fused = result[0]
    assert fused.lexical_rank == 1 and fused.dense_rank == 1
    assert fused.identity.profile_root == lexical_root
    assert math.isclose(fused.fused_score or 0, 2 / 61)
