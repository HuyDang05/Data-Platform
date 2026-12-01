import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.queries import (
    NEIGHBORS,
    PATH_QUERIES,
    path_query,
)


@pytest.mark.security
def test_query_families_are_fixed_parameterized_and_depth_is_closed() -> None:
    assert "$organization_id" in NEIGHBORS
    assert "caller supplied" not in NEIGHBORS
    assert set(PATH_QUERIES) == {1, 2, 3}
    assert path_query(3) is PATH_QUERIES[3] and path_query(3).count("GraphRelationVersion") == 3
    for depth in (0, 4, 99):
        with pytest.raises(ValueError):
            path_query(depth)
    for text in (NEIGHBORS, *PATH_QUERIES.values()):
        # Every hop is tenant-, scope- and manifest-bound; no unbounded variable-length pattern.
        assert "$scope_key" in text and "$manifest_id" in text and "*" not in text
