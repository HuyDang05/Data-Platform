import pytest

from data_platform.layer4_access.m07_context_evidence_composer.domain import (
    FieldState,
    RetrievalScoreSet,
    TypedField,
)


def test_seven_field_states_are_distinct_and_only_valid_has_value() -> None:
    assert len(FieldState) == 7
    assert TypedField(FieldState.VALID, "x").value == "x"
    for state in set(FieldState) - {FieldState.VALID}:
        assert TypedField(state).value is None
    with pytest.raises(ValueError):
        TypedField(FieldState.UNKNOWN, 0)


def test_score_namespaces_stay_separate() -> None:
    scores = RetrievalScoreSet(1, 2.0, 2, 0.8, 1, 0.04, "L4_M04_RRF_V1")
    assert scores.lexical_score != scores.dense_score != scores.fused_score
    with pytest.raises(ValueError):
        RetrievalScoreSet(fused_rank=1, fused_score=0.2, fusion_owner="M07")
