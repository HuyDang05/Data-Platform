from dataclasses import dataclass
from pathlib import Path
from typing import cast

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
from data_platform.layer2.entity_resolution.ports import (
    BlockingIndex,
    ContentStore,
    PolicyCatalog,
    ReviewCapability,
    UnitOfWorkFactory,
)


@dataclass(frozen=True, slots=True)
class EntityResolutionRuntime:
    uow_factory: UnitOfWorkFactory
    policy_catalog: PolicyCatalog
    block_index: BlockingIndex
    content_store: ContentStore
    review_capability: ReviewCapability
    auto_link_enabled: bool
    assist_enabled: bool
    runtime_mounted: bool = True


def build_entity_resolution_runtime(
    *,
    environment: str = "development",
    review_capability: ReviewCapability | None = None,
    auto_link_enabled: bool = False,
    assist_enabled: bool = False,
    uow_factory: UnitOfWorkFactory | None = None,
    policy_catalog: PolicyCatalog | None = None,
    block_index: BlockingIndex | None = None,
    content_store: ContentStore | None = None,
    local_content_root: Path | None = None,
) -> EntityResolutionRuntime:
    if environment == "production":
        raise ValueError("production M05 adapters are not configured")
    capability = review_capability or ReviewCapability()
    if auto_link_enabled:
        raise ValueError("auto-link requires segment promotion evidence")
    if capability.published and not capability.contract_version:
        raise ValueError("published review capability requires contract version")
    return EntityResolutionRuntime(
        uow_factory
        or cast(
            UnitOfWorkFactory,
            InMemoryResolutionUnitOfWorkFactory(InMemoryResolutionStore()),
        ),
        policy_catalog or InMemoryPolicyCatalog(),
        block_index or LocalBlockingIndex(),
        content_store or LocalContentStore(local_content_root),
        capability,
        False,
        assist_enabled,
    )
