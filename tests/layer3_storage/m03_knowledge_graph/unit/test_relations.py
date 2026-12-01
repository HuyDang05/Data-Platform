import pytest

from data_platform.layer3_storage.m03_knowledge_graph.domain.errors import GraphDomainError
from data_platform.layer3_storage.m03_knowledge_graph.domain.relations import (
    ALLOWED_ENDPOINTS,
    DirectedRelation,
    EntityType,
    RelationType,
    validate_endpoints,
)


@pytest.mark.unit
def test_all_six_relation_directions_are_closed_and_preserved() -> None:
    assert len(ALLOWED_ENDPOINTS) == 6
    for relation_type, (source, target) in ALLOWED_ENDPOINTS.items():
        relation = DirectedRelation("r", 1, relation_type, "s", source, "t", target, "a" * 64)
        validate_endpoints(relation, {"s": source, "t": target})
        if source != target:
            with pytest.raises(GraphDomainError):
                DirectedRelation("r", 1, relation_type, "s", target, "t", source, "a" * 64)


@pytest.mark.unit
def test_missing_endpoint_fails_closed() -> None:
    relation = DirectedRelation(
        "r",
        1,
        RelationType.PLACED,
        "customer",
        EntityType.CUSTOMER,
        "order",
        EntityType.ORDER,
        "a" * 64,
    )
    with pytest.raises(GraphDomainError):
        validate_endpoints(relation, {"customer": EntityType.CUSTOMER})
