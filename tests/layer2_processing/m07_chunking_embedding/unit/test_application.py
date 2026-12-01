from data_platform.layer2_processing.m07_chunking_embedding.application.commands.plan_chunk_set import (
    plan_chunk_set,
)
from data_platform.layer2_processing.m07_chunking_embedding.application.models import (
    PlanChunkSetCommand,
)
from data_platform.layer2_processing.m07_chunking_embedding.ports.embedding import (
    ProviderCapability,
)


def test_plan_preflight_accepts_exact_bound_profile() -> None:
    command = PlanChunkSetCommand(
        "org", "cmd", 1, 2, "NORMALIZED_INPUT", "root", "chunk", "embed", "acl"
    )
    result = plan_chunk_set(
        command,
        expected_input_root="root",
        expected_fence=2,
        capability=ProviderCapability(True, "REAL_MODEL", "fingerprint"),
    )
    assert result.state == "PLANNED"
