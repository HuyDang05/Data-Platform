from data_platform.layer2_processing.m05_entity_resolution.domain import (
    BlockHit,
    generate_candidates,
)


def test_candidate_work_is_deterministically_bounded() -> None:
    hits = [BlockHit("anchor", f"m{i:04}", "NAME", 1, "a" * 64) for i in range(201)]
    candidates = generate_candidates(hits, max_candidates=200)
    assert len(candidates) == 200
    assert candidates[0].rank == 0 and candidates[-1].rank == 199
