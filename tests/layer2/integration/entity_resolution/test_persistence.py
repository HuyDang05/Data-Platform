import pytest

from data_platform.layer2.entity_resolution.domain import allocate_entity, snapshot
from data_platform.layer2.entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
)
from data_platform.layer2.entity_resolution.public.v1 import EntityType


def test_append_only_tenant_isolation_and_head_cas() -> None:
    store = InMemoryResolutionStore()
    store.append("members", "org-a", "m", {"checksum": "a"})
    store.append("members", "org-a", "m", {"checksum": "a"})
    assert store.get("members", "org-b", "m") is None
    with pytest.raises(ValueError):
        store.append("members", "org-a", "m", {"checksum": "b"})
    entity_id = allocate_entity("org-a", "m", EntityType.CUSTOMER)
    head = snapshot(entity_id, EntityType.CUSTOMER, ("m",))
    store.compare_and_swap("org-a", entity_id, None, head)
    with pytest.raises(ValueError):
        store.compare_and_swap("org-a", entity_id, None, head)
