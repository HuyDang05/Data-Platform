from data_platform.layer2.chunking_embedding.domain.incremental import affected_partitions


def test_changed_partition_includes_neighbors_and_reuses_outside() -> None:
    plan = affected_partitions(
        ordered_partition_keys=("a", "b", "c", "d"), changed=frozenset({"b"})
    )
    assert plan.affected_partition_keys == {"a", "b", "c"}
    assert plan.reusable_chunk_keys == {"d"}
