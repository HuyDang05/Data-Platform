from data_platform.layer2_processing.m07_chunking_embedding.domain.canonicalization import (
    cache_key,
    domain_hash,
)


def test_domain_separation_and_replay_identity() -> None:
    assert domain_hash("chunk", {"b": 2, "a": 1}) == domain_hash("chunk", {"a": 1, "b": 2})
    assert domain_hash("chunk", {"a": 1}) != domain_hash("artifact", {"a": 1})
    assert cache_key(
        organization_id="a",
        access_partition="x",
        masking_root="m",
        input_hash="i",
        profile_root="p",
    ) != cache_key(
        organization_id="b",
        access_partition="x",
        masking_root="m",
        input_hash="i",
        profile_root="p",
    )
