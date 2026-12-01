from datetime import UTC, datetime

import pytest

from data_platform.layer3_storage.m01_curated_store.domain.identities import (
    EntityIdentity,
    EntityMemberIdentity,
    EntityRelationIdentity,
    VersionedIdentity,
)
from data_platform.layer3_storage.m01_curated_store.domain.membership import (
    ManifestBinding,
    MembershipState,
    ObjectMembership,
    activate_projection,
)

SHA = "b" * 64


def _manifest(version: int) -> ManifestBinding:
    return ManifestBinding(
        "org-1",
        "customer-360",
        f"manifest-{version}",
        version,
        SHA,
        "PUBLISHED",
        "COMPLETE",
        f"route-{version}",
        datetime.now(UTC),
        "corr-1",
    )


@pytest.mark.unit
def test_stable_entity_versions_and_multiple_memberships_are_separate() -> None:
    identity = EntityIdentity("org-1", "customer-1", "CUSTOMER")
    v1 = VersionedIdentity(identity.organization_id, identity.entity_id, 1)
    v2 = VersionedIdentity(identity.organization_id, identity.entity_id, 2)
    memberships = (
        ObjectMembership(_manifest(1), "ENTITY", identity.entity_id, 1, "artifact-1", 1),
        ObjectMembership(_manifest(2), "ENTITY", identity.entity_id, 2, "artifact-2", 1),
    )
    assert v1.stable_id == v2.stable_id == identity.entity_id
    assert len({item.manifest.manifest_id for item in memberships}) == 2


@pytest.mark.unit
def test_owner_member_and_relation_ids_and_endpoints_are_preserved() -> None:
    member = EntityMemberIdentity("org-1", "member-1", "member-version-1", "customer-1")
    relation = EntityRelationIdentity("org-1", "relation-1", 1, "customer-1", "PLACED", "order-1")
    assert member.member_version_id == "member-version-1"
    assert (relation.subject_id, relation.predicate, relation.object_id) == (
        "customer-1",
        "PLACED",
        "order-1",
    )
    with pytest.raises(ValueError):
        relation.require_endpoints("org-1", {"customer-1": "org-1", "order-1": "org-2"})


@pytest.mark.unit
def test_successor_activation_keeps_shared_entity_history() -> None:
    old = ObjectMembership(
        _manifest(1),
        "ENTITY",
        "customer-1",
        1,
        "artifact-1",
        1,
        state=MembershipState.CURRENT,
    )
    new = ObjectMembership(_manifest(2), "ENTITY", "customer-1", 2, "artifact-2", 1)
    projection, changed = activate_projection(
        None,
        _manifest(2),
        (old, new),
        receipt_id="receipt-2",
        receipt_checksum=SHA,
        expected_projection_version=0,
        correlation_id="corr-2",
    )
    assert projection.manifest_version == 2
    assert [item.state for item in changed] == [MembershipState.HISTORICAL, MembershipState.CURRENT]
