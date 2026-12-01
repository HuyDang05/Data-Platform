from data_platform.layer2_processing.m07_chunking_embedding.domain.canonicalization import chunk_key


def test_same_input_has_same_key() -> None:
    values = dict(
        organization_id="o",
        partition_key="p",
        local_anchor="a",
        primary_span_checksums=("1", "2"),
        policy_root="r",
    )
    assert chunk_key(**values) == chunk_key(**values)
