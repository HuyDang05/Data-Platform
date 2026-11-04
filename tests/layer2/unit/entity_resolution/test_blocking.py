import pytest

from data_platform.layer2.entity_resolution.domain import BlockHit, generate_candidates
from data_platform.layer2.entity_resolution.infrastructure.matching import derive_blocks


def test_block_union_dedup_rank_and_bound() -> None:
    hits = [
        BlockHit("b", "a", "EMAIL", 5, "1" * 64),
        BlockHit("a", "b", "PHONE", 10, "2" * 64),
        BlockHit("a", "c", "NAME", 1, "3" * 64),
    ]
    candidates = generate_candidates(hits, max_candidates=1)
    assert len(candidates) == 1 and candidates[0].left == "a"
    assert [item.block_code for item in candidates[0].admissions] == ["PHONE", "EMAIL"]
    assert (
        derive_blocks({"email": "a@example.test", "ignored": "x"}, b"tenant-key")[0][0]
        == "NORMALIZED_EMAIL"
    )
    with pytest.raises(ValueError):
        generate_candidates(hits, max_candidates=0)
