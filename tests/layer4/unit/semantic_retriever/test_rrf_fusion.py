import math
from dataclasses import replace

from tests.layer4.semantic_retriever_support import make_candidate

from data_platform.layer4.semantic_retriever.domain.fusion import reciprocal_rank_fuse
from data_platform.layer4.semantic_retriever.domain.values import Modality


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
