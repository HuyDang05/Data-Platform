from dataclasses import dataclass

from data_platform.layer2.entity_resolution.infrastructure import (
    InMemoryPolicyCatalog,
    LocalBlockingIndex,
    LocalContentStore,
)
from data_platform.layer2.entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
)
from data_platform.layer2.entity_resolution.infrastructure.db.unit_of_work import (
    InMemoryResolutionUnitOfWorkFactory,
)
from data_platform.layer2.entity_resolution.ports import ReviewCapability


@dataclass(frozen=True, slots=True)
class EntityResolutionRuntime:
    uow_factory: InMemoryResolutionUnitOfWorkFactory
    policy_catalog: InMemoryPolicyCatalog
    block_index: LocalBlockingIndex
    content_store: LocalContentStore
    review_capability: ReviewCapability
    auto_link_enabled: bool
    assist_enabled: bool


def build_entity_resolution_runtime(
    *,
    environment: str = "development",
    review_capability: ReviewCapability | None = None,
    auto_link_enabled: bool = False,
    assist_enabled: bool = False,
) -> EntityResolutionRuntime:
    if environment == "production":
        raise ValueError("production M05 adapters are not configured")
    capability = review_capability or ReviewCapability()
    if auto_link_enabled:
        raise ValueError("auto-link requires segment promotion evidence")
    if capability.published and not capability.contract_version:
        raise ValueError("published review capability requires contract version")
    return EntityResolutionRuntime(
        InMemoryResolutionUnitOfWorkFactory(InMemoryResolutionStore()),
        InMemoryPolicyCatalog(),
        LocalBlockingIndex(),
        LocalContentStore(),
        capability,
        False,
        assist_enabled,
    )
