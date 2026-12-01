import pytest

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import EvidencePointerV1
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphEntityV1,
    GraphRelationV1,
    GraphWritePageV1,
)

SHA = "a" * 64


@pytest.fixture
def graph_page() -> GraphWritePageV1:
    evidence = EvidencePointerV1(evidence_root=SHA, reference_ids=("evidence-1",))
    customer = GraphEntityV1(
        stable_id="customer-1",
        entity_type="CUSTOMER",
        snapshot_id="snapshot-customer",
        snapshot_version=1,
        snapshot_checksum=SHA,
        materialized_checksum=SHA,
        evidence=evidence,
    )
    order = GraphEntityV1(
        stable_id="order-1",
        entity_type="ORDER",
        snapshot_id="snapshot-order",
        snapshot_version=1,
        snapshot_checksum=SHA,
        materialized_checksum=SHA,
        evidence=evidence,
    )
    relation = GraphRelationV1(
        relation_id="relation-1",
        relation_version=1,
        relation_checksum=SHA,
        relation_type="PLACED",
        source_stable_id="customer-1",
        source_type="CUSTOMER",
        target_stable_id="order-1",
        target_type="ORDER",
        materialized_checksum=SHA,
        evidence=evidence,
    )
    return GraphWritePageV1(
        organization_id="org-1",
        route_id="route-1",
        scope_key="scope-1",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=SHA,
        artifact_id="artifact-1",
        artifact_version=1,
        artifact_checksum=SHA,
        owner_root=SHA,
        page_key="page-1",
        page_checksum=SHA,
        idempotency_key="idempotency-1",
        reference_receipt={
            "receipt_id": "receipt-1",
            "receipt_checksum": SHA,
            "reference_set_root": SHA,
        },
        entities=(customer, order),
        relations=(relation,),
    )
