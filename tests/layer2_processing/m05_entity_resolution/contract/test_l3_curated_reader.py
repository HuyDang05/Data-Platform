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

SHA = "b" * 64


def _member(organization_id: str = "org-1") -> ExactEntityMemberRefV2:
    return ExactEntityMemberRefV2(
        organization_id=organization_id,
        logical_member_id=SHA,
        member_version_id=SHA,
        entity_type="CUSTOMER",
        normalized_output=ExactRefV1(
            owner="L2-M04",
            kind="NORMALIZED_OUTPUT",
            organization_id=organization_id,
            object_id="output-1",
            version=1,
            schema_name="normalization.output",
            schema_version="2.0",
            checksum=SHA,
        ),
        evidence_root=SHA,
        member_checksum=SHA,
    )


@pytest.mark.contract
def test_l3_consumer_reads_stable_batch_bound_entity_graph() -> None:
    request = EntityResolutionBatchReadRequestV2(
        organization_id="org-1",
        consumer_module="L3-M01",
        batch_id=uuid4(),
        batch_version=1,
        root_checksum=SHA,
    )
    member = _member()
    membership = EntityMembershipV2(
        organization_id="org-1",
        entity_id="customer-1",
        snapshot_id=SHA,
        member=member,
        decision_id=SHA,
        state="ACTIVE",
        membership_checksum=SHA,
    )
    relation = UpstreamEntityRelationRefV2(
        organization_id="org-1",
        relation_id=SHA,
        relation_type="PLACED",
        source_entity_id="customer-1",
        target_entity_id="order-1",
        evidence_root=SHA,
        relation_checksum=SHA,
    )
    snapshot = CanonicalEntitySnapshotV2(
        organization_id="org-1",
        entity_id="customer-1",
        entity_type="CUSTOMER",
        snapshot_id=SHA,
        snapshot_version=1,
        memberships=(membership,),
        relations=(relation,),
        policy_checksum=SHA,
        snapshot_checksum=SHA,
    )
    page = EntityResolutionBatchPageV2(
        organization_id="org-1",
        batch_id=request.batch_id,
        batch_version=1,
        root_checksum=SHA,
        members=(member,),
        memberships=(membership,),
        snapshots=(snapshot,),
        relations=(relation,),
        page_checksum=SHA,
    )
    assert page.snapshots[0].memberships[0].member.member_version_id == SHA
    assert page.relations[0].target_entity_id == "order-1"


@pytest.mark.contract
def test_entity_page_rejects_cross_tenant_endpoints_and_evidence() -> None:
    relation = UpstreamEntityRelationRefV2(
        organization_id="org-2",
        relation_id=SHA,
        relation_type="PLACED",
        source_entity_id="customer-1",
        target_entity_id="order-1",
        evidence_root=SHA,
        relation_checksum=SHA,
    )
    with pytest.raises(ValidationError):
        EntityResolutionBatchPageV2(
            organization_id="org-1",
            batch_id=uuid4(),
            batch_version=1,
            root_checksum=SHA,
            relations=(relation,),
            page_checksum=SHA,
        )
