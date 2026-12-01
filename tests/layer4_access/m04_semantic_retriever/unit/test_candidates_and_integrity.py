from dataclasses import replace

import pytest

from data_platform.layer4_access.m04_semantic_retriever.domain.candidates import (
    SemanticCandidate,
    validate_ranked_list,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import make_candidate


def test_modality_candidate_preserves_raw_rank_score_path_and_pointer() -> None:
    candidate = make_candidate(Modality.LEXICAL, score=9.75)
    semantic = SemanticCandidate.from_modality(candidate)
    assert semantic.lexical_rank == 1
    assert semantic.lexical_score == 9.75
    assert semantic.lexical_search_path == "EXACT"
    assert semantic.metadata.citation.citation_map_id == "citation-001"
    assert semantic.hydration_status == "POINTER_ONLY"


def test_same_list_duplicates_and_sparse_ranks_are_rejected() -> None:
    first = make_candidate(Modality.DENSE)
    with pytest.raises(ValueError):
        validate_ranked_list((first, first), Modality.DENSE)
    with pytest.raises(ValueError):
        validate_ranked_list((replace(first, rank=2),), Modality.DENSE)


def test_cross_list_metadata_conflict_is_rejected() -> None:
    lexical = SemanticCandidate.from_modality(make_candidate(Modality.LEXICAL))
    dense = make_candidate(Modality.DENSE)
    dense = replace(dense, metadata=replace(dense.metadata, artifact_id="artifact-other"))
    with pytest.raises(ValueError):
        lexical.merge(dense)


def test_non_finite_score_is_rejected() -> None:
    with pytest.raises(ValueError):
        make_candidate(Modality.DENSE, score=float("nan"))
