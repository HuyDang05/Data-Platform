from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityMembershipV2,
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters import (
    complete_endpoint_index,
)


def _sha(character: str) -> str:
    return character * 64


def _snapshot(entity_id: str, entity_type: str, character: str) -> CanonicalEntitySnapshotV2:
    checksum = _sha(character)
    member = ExactEntityMemberRefV2(
        organization_id="org-1",
        logical_member_id=checksum,
        member_version_id=checksum,
        entity_type=entity_type,
        normalized_output=ExactRefV1(
            owner="L2-M04",
            kind="NORMALIZED_OUTPUT",
            organization_id="org-1",
            object_id=f"output-{entity_id}",
            version=1,
            schema_name="normalization.output",
            schema_version="2.0",
            checksum=checksum,
        ),
        evidence_root=checksum,
        member_checksum=checksum,
    )
    membership = EntityMembershipV2(
        organization_id="org-1",
        entity_id=entity_id,
        snapshot_id=checksum,
        member=member,
        decision_id=checksum,
        state="ACTIVE",
        membership_checksum=checksum,
    )
    return CanonicalEntitySnapshotV2(
        organization_id="org-1",
        entity_id=entity_id,
        entity_type=entity_type,
        snapshot_id=checksum,
        snapshot_version=1,
        memberships=(membership,),
        policy_checksum=checksum,
        snapshot_checksum=checksum,
    )


@pytest.mark.contract
def test_l3_m03_has_complete_same_batch_typed_endpoints() -> None:
    request = EntityResolutionBatchReadRequestV2(
        organization_id="org-1",
        consumer_module="L3-M03",
        batch_id=uuid4(),
        batch_version=1,
        root_checksum=_sha("a"),
    )
    customer = _snapshot("customer-1", "CUSTOMER", "b")
    order = _snapshot("order-1", "ORDER", "c")
    relation = UpstreamEntityRelationRefV2(
        organization_id="org-1",
        relation_id=_sha("d"),
        relation_type="PLACED",
        source_entity_id="customer-1",
        target_entity_id="order-1",
        evidence_root=_sha("e"),
        relation_checksum=_sha("f"),
    )
    page = EntityResolutionBatchPageV2(
        organization_id="org-1",
        batch_id=request.batch_id,
        batch_version=1,
        root_checksum=request.root_checksum,
        snapshots=(customer, order),
        relations=(relation,),
        page_checksum=_sha("1"),
    )
    assert complete_endpoint_index(page) == {
        "customer-1": ("CUSTOMER", _sha("b")),
        "order-1": ("ORDER", _sha("c")),
    }


@pytest.mark.contract
def test_l3_m03_missing_endpoint_and_existing_consumer_compatibility() -> None:
    assert (
        EntityResolutionBatchReadRequestV2(
            organization_id="org-1",
            consumer_module="L3-M01",
            batch_id=uuid4(),
            batch_version=1,
            root_checksum=_sha("a"),
        ).consumer_module
        == "L3-M01"
    )
    customer = _snapshot("customer-1", "CUSTOMER", "b")
    relation = UpstreamEntityRelationRefV2(
        organization_id="org-1",
        relation_id=_sha("d"),
        relation_type="PLACED",
        source_entity_id="customer-1",
        target_entity_id="order-1",
        evidence_root=_sha("e"),
        relation_checksum=_sha("f"),
    )
    page = EntityResolutionBatchPageV2(
        organization_id="org-1",
        batch_id=uuid4(),
        batch_version=1,
        root_checksum=_sha("a"),
        snapshots=(customer,),
        relations=(relation,),
        page_checksum=_sha("1"),
    )
    with pytest.raises(ValueError, match="endpoint"):
        complete_endpoint_index(page)
    with pytest.raises(ValidationError):
        EntityResolutionBatchReadRequestV2(
            organization_id="org-1",
            consumer_module="UNKNOWN",
            batch_id=uuid4(),
            batch_version=1,
            root_checksum=_sha("a"),
        )
