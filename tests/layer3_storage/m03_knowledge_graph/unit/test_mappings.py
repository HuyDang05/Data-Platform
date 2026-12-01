import pytest

from data_platform.layer3_storage.m03_knowledge_graph.domain.errors import GraphDomainError
from data_platform.layer3_storage.m03_knowledge_graph.domain.mappings import (
    SemanticMapping,
    SemanticProjection,
    deduplicate_upstream_relations,
)


@pytest.mark.unit
def test_mapping_is_disabled_by_default_and_upstream_relation_deduplicates() -> None:
    mapping = SemanticMapping("m", 1, "a" * 64, False, "b" * 64, "c" * 64)
    with pytest.raises(GraphDomainError):
        mapping.require_active()
    projection = SemanticProjection("a", 1, "d" * 64, "ACCEPTED", "e" * 64, True, "r-1")
    assert deduplicate_upstream_relations((projection, projection)) == {"r-1": projection}


@pytest.mark.unit
def test_nonaccepted_or_incomplete_semantics_fail_closed() -> None:
    with pytest.raises(GraphDomainError):
        SemanticProjection("a", 1, "d" * 64, "REJECTED", "e" * 64, True).validate()
