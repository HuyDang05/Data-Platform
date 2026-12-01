"""Typed endpoint, adjacency, cycle and reverse-orientation admission."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.errors import IntegrityError
from data_platform.layer4_access.m05_graph_retriever.domain.topology import StoredEdge
from data_platform.layer4_access.m05_graph_retriever.domain.values import (
    EntityType,
    MembershipState,
    RelationType,
    TraversalOrientation,
)
from tests.layer4_access.support.graph_retriever_support import SHA_D, path


@pytest.mark.unit
def test_forward_and_reverse_traversal_preserve_stored_direction() -> None:
    assert path().admit()[0].traversal_orientation is TraversalOrientation.FORWARD
    reverse = path(reverse=True).admit()[0]
    assert reverse.traversal_orientation is TraversalOrientation.REVERSE
    assert reverse.edge.source_type is EntityType.CUSTOMER


@pytest.mark.unit
def test_wrong_relation_endpoint_types_are_rejected() -> None:
    with pytest.raises(IntegrityError):
        StoredEdge(
            "r",
            RelationType.CONCERNS_ORDER,
            1,
            SHA_D,
            "order",
            EntityType.ORDER,
            "ticket",
            EntityType.TICKET_COMPLAINT,
            MembershipState.CURRENT,
        )
