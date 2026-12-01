import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2.snapshots import (
    ChunkInputProfile,
    SnapshotNodeV2,
)

ROOT = "a" * 64


def test_m07_snapshot_requires_exact_profiles() -> None:
    node = SnapshotNodeV2(
        node_key="asset:embedding",
        asset_id="asset",
        target_module="L2-M07",
        operation="CHUNK_AND_EMBED",
        activation_mode="CONDITIONAL",
        chunk_input_profile=ChunkInputProfile.DOCUMENT_TEXT,
        chunk_policy_root=ROOT,
        embedding_profile_root=ROOT,
    )
    assert node.chunk_input_profile == ChunkInputProfile.DOCUMENT_TEXT
    with pytest.raises(ValidationError):
        SnapshotNodeV2(
            node_key="x",
            target_module="L2-M07",
            operation="CHUNK_AND_EMBED",
            activation_mode="CONDITIONAL",
        )


def test_non_m07_cannot_claim_embedding_profile() -> None:
    with pytest.raises(ValidationError):
        SnapshotNodeV2(
            node_key="x",
            target_module="L2-M06",
            operation="EXTRACT_SEMANTICS",
            activation_mode="CONDITIONAL",
            chunk_policy_root=ROOT,
        )
