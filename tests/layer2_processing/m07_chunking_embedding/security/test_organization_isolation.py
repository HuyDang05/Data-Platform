from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.cache import (
    scoped_cache_key,
)


def test_same_text_isolated_by_tenant_acl_and_masking() -> None:
    base = dict(input_hash="same", profile_root="profile")
    keys = {
        scoped_cache_key(organization_id="a", access_partition="x", masking_root="m", **base),
        scoped_cache_key(organization_id="b", access_partition="x", masking_root="m", **base),
        scoped_cache_key(organization_id="a", access_partition="y", masking_root="m", **base),
        scoped_cache_key(organization_id="a", access_partition="x", masking_root="n", **base),
    }
    assert len(keys) == 4
