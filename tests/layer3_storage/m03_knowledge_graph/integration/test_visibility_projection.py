import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.visibility import (
    GraphVisibilityCommandV1,
)

SHA = "a" * 64


def _command(version: int, expected: int, previous: int | None) -> GraphVisibilityCommandV1:
    return GraphVisibilityCommandV1(
        organization_id="org-1",
        command_id=f"command-{version}",
        command_checksum=SHA,
        action="ACTIVATE",
        scope_key="scope-1",
        manifest_id=f"manifest-{version}",
        manifest_version=version,
        manifest_checksum=SHA,
        completed_receipt_id="receipt-1",
        completed_receipt_checksum=SHA,
        expected_previous_manifest_version=previous,
        expected_projection_version=expected,
    )


@pytest.mark.integration
def test_visibility_projection_cas_and_late_manifest() -> None:
    repository = InMemoryGraphRepository()
    assert repository.apply_visibility(_command(2, 0, None)).status == "APPLIED"
    assert repository.apply_visibility(_command(1, 1, 2)).status == "STALE"
    assert repository.apply_visibility(_command(3, 0, 2)).status == "STALE"
