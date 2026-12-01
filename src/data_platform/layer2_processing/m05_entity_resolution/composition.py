from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from data_platform.layer2_processing.m05_entity_resolution.application.commands.decide_review import (
    DecideEntityReview,
)
from data_platform.layer2_processing.m05_entity_resolution.application.queries.read_resolution_v2 import (
    ReadResolutionV2,
)
from data_platform.layer2_processing.m05_entity_resolution.application.runtime_engine import (
    ResolutionRuntimeEngine,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    InMemoryPolicyCatalog,
    LocalBlockingIndex,
    LocalContentStore,
    seed_development_resolution_catalog,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.unit_of_work import (
    InMemoryResolutionUnitOfWorkFactory,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.reader_v2_durable import (
    DurableResolutionReaderV2Store,
)
from data_platform.layer2_processing.m05_entity_resolution.ports import (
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
    engine: ResolutionRuntimeEngine
    auto_link_enabled: bool
    assist_enabled: bool
    runtime_mounted: bool = True
    #: Exact V2 graph reader for M06/M08 over the durable M05 collections.
    reader_v2: ReadResolutionV2 | None = None
    #: Operator approve/reject of M05 review requirements.
    decide_review: DecideEntityReview | None = None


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
    organization_id: str | None = None,
    block_key_provider: Callable[[str], bytes] | None = None,
) -> EntityResolutionRuntime:
    if environment in {"production", "production_like"}:
        if (
            uow_factory is None
            or policy_catalog is None
            or block_index is None
            or content_store is None
        ):
            raise ValueError("production-like M05 requires persistent adapters")
        if block_key_provider is None:
            raise ValueError("production-like M05 requires an organization HMAC key provider")
        if isinstance(cast(object, uow_factory), InMemoryResolutionUnitOfWorkFactory):
            raise ValueError("in-memory M05 repository is forbidden in production-like")
        if isinstance(policy_catalog, InMemoryPolicyCatalog):
            raise ValueError("in-memory M05 policy catalog is forbidden in production-like")
        if isinstance(block_index, LocalBlockingIndex):
            raise ValueError("local M05 index is forbidden in production-like")
        if isinstance(content_store, LocalContentStore):
            raise ValueError("local M05 content store is forbidden in production-like")
    capability = review_capability or ReviewCapability()
    if auto_link_enabled:
        raise ValueError("auto-link requires segment promotion evidence")
    if capability.published and not capability.contract_version:
        raise ValueError("published review capability requires contract version")
    selected_uow = uow_factory or cast(
        UnitOfWorkFactory,
        InMemoryResolutionUnitOfWorkFactory(InMemoryResolutionStore()),
    )
    selected_catalog = cast(PolicyCatalog, policy_catalog or InMemoryPolicyCatalog())
    selected_index = block_index or LocalBlockingIndex()
    selected_content = content_store or LocalContentStore(local_content_root)
    if organization_id is not None and environment in {"development", "checkpoint"}:
        seed_development_resolution_catalog(selected_catalog, organization_id)
    engine = ResolutionRuntimeEngine(
        policy_catalog=selected_catalog,
        block_index=selected_index,
        content_store=selected_content,
        uow_factory=selected_uow,
        block_key_provider=block_key_provider,
    )
    list_assignments = getattr(selected_catalog, "list_current_assignments", None)
    return EntityResolutionRuntime(
        selected_uow,
        selected_catalog,
        selected_index,
        selected_content,
        capability,
        engine,
        False,
        assist_enabled,
        reader_v2=ReadResolutionV2(DurableResolutionReaderV2Store(selected_uow)),
        decide_review=DecideEntityReview(
            selected_uow,
            list_assignments if callable(list_assignments) else (lambda _organization: ()),
        ),
    )
