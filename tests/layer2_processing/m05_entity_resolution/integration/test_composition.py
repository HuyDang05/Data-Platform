import pytest

from data_platform.layer2_processing.m05_entity_resolution.composition import (
    build_entity_resolution_runtime,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    InMemoryPolicyCatalog,
    LocalBlockingIndex,
    LocalContentStore,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.unit_of_work import (
    InMemoryResolutionUnitOfWorkFactory,
)
from data_platform.layer2_processing.m05_entity_resolution.ports import ReviewCapability


def test_local_runtime_keeps_review_auto_link_and_assist_gated() -> None:
    runtime = build_entity_resolution_runtime()
    assert (
        not runtime.review_capability.published
        and not runtime.auto_link_enabled
        and not runtime.assist_enabled
    )
    with pytest.raises(ValueError):
        build_entity_resolution_runtime(auto_link_enabled=True)
    with pytest.raises(ValueError):
        build_entity_resolution_runtime(review_capability=ReviewCapability(published=True))


def test_production_like_runtime_rejects_every_local_or_in_memory_adapter() -> None:
    with pytest.raises(ValueError, match="in-memory M05 repository"):
        build_entity_resolution_runtime(
            environment="production_like",
            uow_factory=InMemoryResolutionUnitOfWorkFactory(InMemoryResolutionStore()),
            policy_catalog=InMemoryPolicyCatalog(),
            block_index=LocalBlockingIndex(),
            content_store=LocalContentStore(),
            block_key_provider=lambda _: b"protected",
        )
