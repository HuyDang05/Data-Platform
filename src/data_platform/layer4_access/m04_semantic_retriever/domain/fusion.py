"""Deterministic single-owner reciprocal-rank fusion for L4-M04."""

from dataclasses import replace
from typing import Literal

from .candidates import ModalityCandidate, SemanticCandidate, validate_ranked_list
from .values import Modality

RRF_K = 60
FUSION_OWNER: Literal["L4_M04_RRF_V1"] = "L4_M04_RRF_V1"


def reciprocal_rank_fuse(
    lexical: tuple[ModalityCandidate, ...],
    dense: tuple[ModalityCandidate, ...],
    *,
    top_k: int,
) -> tuple[SemanticCandidate, ...]:
    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be in 1..20")
    validate_ranked_list(lexical, Modality.LEXICAL)
    validate_ranked_list(dense, Modality.DENSE)
    # Lexical first: a chunk found by both branches keeps the lexical profile identity.
    by_identity: dict[object, SemanticCandidate] = {}
    for item in (*lexical, *dense):
        key = item.identity.chunk_key
        current = by_identity.get(key)
        by_identity[key] = (
            SemanticCandidate.from_modality(item) if current is None else current.merge(item)
        )
    scored: list[SemanticCandidate] = []
    for semantic in by_identity.values():
        score = 0.0
        if semantic.lexical_rank is not None:
            score += 1.0 / (RRF_K + semantic.lexical_rank)
        if semantic.dense_rank is not None:
            score += 1.0 / (RRF_K + semantic.dense_rank)
        scored.append(replace(semantic, fused_score=score, fusion_owner=FUSION_OWNER))
    scored.sort(key=lambda item: (-float(item.fused_score or 0.0), item.identity.chunk_id))
    return tuple(replace(item, fused_rank=index) for index, item in enumerate(scored[:top_k], 1))


__all__ = ["FUSION_OWNER", "RRF_K", "reciprocal_rank_fuse"]
