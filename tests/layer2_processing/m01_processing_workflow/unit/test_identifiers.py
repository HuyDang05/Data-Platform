from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    semantic_effect_key,
    semantic_intake_key,
)


def test_semantic_keys_are_stable_and_bound() -> None:
    args = dict(
        contract_major=1,
        organization_id="org",
        source_id=UUID(int=1),
        config_version_id=UUID(int=2),
        manifest_id=UUID(int=3),
        manifest_version=1,
    )
    first = semantic_intake_key(**args)
    assert first == semantic_intake_key(**args)
    assert first != semantic_intake_key(**{**args, "organization_id": "other"})
    assert semantic_effect_key(
        semantic_key=first, snapshot_checksum="a" * 64, node_key="asset:read"
    ) == semantic_effect_key(semantic_key=first, snapshot_checksum="a" * 64, node_key="asset:read")
