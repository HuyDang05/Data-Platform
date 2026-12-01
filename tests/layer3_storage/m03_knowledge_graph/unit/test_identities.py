import pytest

from data_platform.layer3_storage.m03_knowledge_graph.domain.identities import (
    EntityVersionIdentity,
    StableEntityIdentity,
)


@pytest.mark.unit
def test_stable_identity_is_tenant_scoped_and_version_is_immutable() -> None:
    left = StableEntityIdentity("org-a", "customer-1")
    right = StableEntityIdentity("org-b", "customer-1")
    assert left != right
    version = EntityVersionIdentity("org-a", "customer-1", "snapshot-1", 1, "a" * 64)
    with pytest.raises((AttributeError, TypeError)):
        version.snapshot_version = 2  # type: ignore[misc]
