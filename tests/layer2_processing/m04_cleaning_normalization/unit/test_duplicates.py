import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    BindingMismatch,
    DuplicateCandidate,
    group_candidates,
)


def test_duplicate_grouping_is_annotation_only_and_source_scoped() -> None:
    candidates = tuple(
        DuplicateCandidate("org", "source", "asset", member, "a" * 64) for member in ("r2", "r1")
    )
    group = group_candidates(candidates)[0]
    assert group.member_ids == ("r1", "r2")
    with pytest.raises(BindingMismatch):
        group_candidates(
            (candidates[0], DuplicateCandidate("org", "other", "asset", "r3", "a" * 64))
        )
