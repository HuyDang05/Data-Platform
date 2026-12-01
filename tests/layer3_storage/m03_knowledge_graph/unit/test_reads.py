import pytest

from data_platform.layer3_storage.m03_knowledge_graph.application import ReadGraphNeighbors
from data_platform.layer3_storage.m03_knowledge_graph.domain.errors import GraphDomainError
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.read import GraphReadRequestV1

SHA = "a" * 64


def _request(role: str = "GRAPH_READ") -> GraphReadRequestV1:
    return GraphReadRequestV1(
        query="NEIGHBORS",
        organization_id="org-1",
        authorization={
            "principal_id": "user-1",
            "roles": [role],
            "data_scopes": ["scope-1"],
            "purpose_code": "support",
            "policy_version": "1",
        },
        selector={"mode": "CURRENT", "scope_key": "scope-1", "current_token": SHA},
        anchor_stable_id="customer-1",
    )


@pytest.mark.unit
def test_read_authorization_and_visibility_lag_fail_closed() -> None:
    repository = InMemoryGraphRepository()
    assert ReadGraphNeighbors(repository).execute(_request()).status == "NOT_READY"
    with pytest.raises(GraphDomainError):
        ReadGraphNeighbors(repository).execute(_request("VIEWER"))
