from data_platform.layer2_processing.m05_entity_resolution.domain import (
    AttributeEvidence,
    add_member,
    allocate_entity,
    select_attribute,
    snapshot,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityType


def test_stable_singleton_replay_and_survivorship() -> None:
    entity_id = allocate_entity("org-a", "member-a", EntityType.CUSTOMER)
    assert entity_id == allocate_entity("org-a", "member-a", EntityType.CUSTOMER)
    first = snapshot(entity_id, EntityType.CUSTOMER, ("member-a",))
    assert add_member(first, "member-a") is first
    second = add_member(first, "member-b")
    assert second.members == ("member-a", "member-b") and second.predecessor == first.checksum
    selected = select_attribute(
        (AttributeEvidence("e1", 10, 1, "m2"), AttributeEvidence("e2", 10, 2, "m1"))
    )
    assert selected.selected.evidence_id == "e2" and selected.alternatives[0].evidence_id == "e1"
