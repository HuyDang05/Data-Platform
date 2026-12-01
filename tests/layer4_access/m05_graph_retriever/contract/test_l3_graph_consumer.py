"""Consumer expectations expose current L3 evidence gaps without invention."""

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.public.v1 import (
    GraphEdgeV1,
    GraphNodeV1,
    GraphReadResultV1,
)
from data_platform.layer4_access.m05_graph_retriever.infrastructure.l3_graph import from_l3_response
from tests.layer4_access.support.graph_retriever_support import SHA_A, SHA_B, SHA_D


@pytest.mark.contract
def test_node_version_and_edge_evidence_are_not_invented() -> None:
    node = GraphNodeV1(
        stable_id="customer-1",
        entity_type="CUSTOMER",
        snapshot_checksum=SHA_A,
        artifact_id="artifact-1",
        artifact_checksum=SHA_B,
        membership_state="CURRENT",
        evidence_reference_ids=("evidence-1",),
    )
    edge = GraphEdgeV1(
        relation_id="relation-1",
        relation_type="PLACED",
        relation_version=1,
        relation_checksum=SHA_D,
        source_stable_id="customer-1",
        source_type="CUSTOMER",
        target_stable_id="order-1",
        target_type="ORDER",
        membership_state="CURRENT",
    )
    result = from_l3_response(GraphReadResultV1(status="READY", nodes=(node,), edges=(edge,)))
    assert result.nodes[0].artifact_version is None
    assert result.edges[0].evidence_reference_ids == ()
