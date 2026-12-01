import pytest

from data_platform.layer3_storage.m03_knowledge_graph.domain.errors import GraphDomainError
from data_platform.layer3_storage.m03_knowledge_graph.domain.membership import (
    MembershipState,
    ScopeProjection,
)


@pytest.mark.unit
def test_visibility_cas_rejects_late_head_and_detects_lag() -> None:
    projection = ScopeProjection("org", "scope")
    current = projection.activate(
        manifest_id="v2",
        manifest_version=2,
        manifest_checksum="b" * 64,
        expected_previous_manifest_version=None,
        expected_projection_version=0,
    )
    assert current.state == MembershipState.CURRENT
    current.require_current_token("b" * 64)
    with pytest.raises(GraphDomainError):
        current.activate(
            manifest_id="v1",
            manifest_version=1,
            manifest_checksum="a" * 64,
            expected_previous_manifest_version=2,
            expected_projection_version=1,
        )
    with pytest.raises(GraphDomainError):
        current.require_current_token("c" * 64)
