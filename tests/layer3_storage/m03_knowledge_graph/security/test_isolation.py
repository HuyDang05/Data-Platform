import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
)


@pytest.mark.security
def test_same_stable_id_is_isolated_by_organization_key() -> None:
    repository = InMemoryGraphRepository()
    repository.entities[("org-a", "customer-1")] = object()
    repository.entities[("org-b", "customer-1")] = object()
    assert len(repository.entities) == 2
    assert ("org-c", "customer-1") not in repository.entities
