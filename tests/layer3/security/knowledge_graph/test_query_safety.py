import pytest

from data_platform.layer3.knowledge_graph.infrastructure.neo4j.queries import NEIGHBORS, path_query


@pytest.mark.security
def test_query_families_are_fixed_parameterized_and_depth_is_closed() -> None:
    assert "$organization_id" in NEIGHBORS
    assert "caller supplied" not in NEIGHBORS
    assert "*6" in path_query(3)
    for depth in (0, 4, 99):
        with pytest.raises(ValueError):
            path_query(depth)
