import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.mappings import (
    SemanticMappingDescriptorV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.materialization import (
    GraphMaterializationTaskV1,
)

SHA = "a" * 64


@pytest.mark.contract
def test_materialization_task_is_exact_and_mapping_is_disabled_by_default() -> None:
    task = GraphMaterializationTaskV1(
        organization_id="org-1",
        route_id="route-1",
        scope_key="scope-1",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=SHA,
        group="ENTITY_RESOLUTION",
        producer_module="L2-M05",
        artifact_id="artifact-1",
        artifact_version=1,
        artifact_checksum=SHA,
        owner_root=SHA,
        reference_receipt_id="receipt-1",
        reference_receipt_checksum=SHA,
    )
    assert task.producer_module == "L2-M05"
    mapping = SemanticMappingDescriptorV1(
        mapping_id="mapping-1",
        mapping_version=1,
        mapping_root=SHA,
        artifact_kinds=("RELATIONSHIP_CLAIM",),
        semantic_key_pattern="relationship.*",
        schema_root=SHA,
        policy_root=SHA,
        result_kind="RELATION_BINDING",
        result_relation_type="PLACED",
        subject_types=("CUSTOMER",),
        object_types=("ORDER",),
    )
    assert mapping.active is False
    with pytest.raises(ValidationError):
        SemanticMappingDescriptorV1.model_validate(mapping.model_dump() | {"active": True})
