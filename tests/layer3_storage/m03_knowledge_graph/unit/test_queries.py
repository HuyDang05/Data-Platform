import pytest

from data_platform.layer3_storage.m03_knowledge_graph.domain.queries import (
    QueryBounds,
    QueryFamily,
    ordering_key,
)


@pytest.mark.unit
def test_query_bounds_and_ordering_are_closed() -> None:
    assert QueryBounds(QueryFamily.PATH, 3, 100, 5000).depth == 3
    assert ordering_key(("a", "b")) < ordering_key(("a", "b", "c"))
    for kwargs in ({"depth": 4}, {"limit": 101}, {"timeout_ms": 9}):
        with pytest.raises(ValueError):
            QueryBounds(QueryFamily.PATH, **kwargs)
