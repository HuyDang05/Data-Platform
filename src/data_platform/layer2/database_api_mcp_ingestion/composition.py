"""Capability-gated, module-local composition for L2-M02."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from uuid6 import uuid7

from data_platform.layer2.database_api_mcp_ingestion.application import (
    ConsumeStep,
    IngestNextBatch,
    ReadRawBatch,
    ReadRawCollectionPage,
    RecoverIngestion,
    ResolveRawBatchReference,
    ResolveRawCollectionReference,
    TerminalizeCollection,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.content import (
    build_local_content_store,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.db import (
    InMemoryIngestionStore,
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.policy_catalog import (
    StaticIngestionPolicyCatalog,
)
from data_platform.layer2.database_api_mcp_ingestion.ports import (
    PublishedStructuredAssetReader,
    RawContentStore,
    UnitOfWorkFactory,
)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class Uuid7Generator:
    def new(self) -> UUID:
        return uuid7()


@dataclass(frozen=True, slots=True)
class DatabaseApiMcpIngestionGate:
    contract_bridge_passed: bool
    runtime_enabled: bool
    checkpoint_approved: bool
    profile: Literal["development", "checkpoint", "production", "production_like"]


@dataclass(frozen=True, slots=True)
class DatabaseApiMcpIngestionComposition:
    consume_step: ConsumeStep
    ingest_next_batch: IngestNextBatch
    recover_ingestion: RecoverIngestion
    read_raw_batch: ReadRawBatch
    resolve_raw_batch_reference: ResolveRawBatchReference
    terminalize_collection: TerminalizeCollection
    read_raw_collection_page: ReadRawCollectionPage
    resolve_raw_collection_reference: ResolveRawCollectionReference
    store: object | None
    runtime_mounted: bool = False


def build_database_api_mcp_ingestion_composition(
    gate: DatabaseApiMcpIngestionGate,
    *,
    reader: PublishedStructuredAssetReader,
    content: RawContentStore | None = None,
    local_content_root: Path | None = None,
    uow_factory: UnitOfWorkFactory | None = None,
) -> DatabaseApiMcpIngestionComposition:
    if not gate.contract_bridge_passed:
        raise ValueError("CP-L2-00 contract bridge capability is required")
    if not gate.runtime_enabled or not gate.checkpoint_approved:
        raise ValueError("M02 module runtime requires explicit CP-L2-01 approval")
    selected_content = content
    if selected_content is None:
        if local_content_root is None:
            raise ValueError("an M02 raw-content adapter is required")
        selected_content = build_local_content_store(local_content_root, profile=gate.profile)
    store: object | None = None
    uow = uow_factory
    if uow is None:
        store = InMemoryIngestionStore()
        uow = InMemoryUnitOfWorkFactory(store)
    clock = SystemClock()
    ids = Uuid7Generator()
    policies = StaticIngestionPolicyCatalog()
    consume = ConsumeStep(uow, clock, ids)
    ingest = IngestNextBatch(uow, reader, selected_content, policies, clock, ids)
    return DatabaseApiMcpIngestionComposition(
        consume,
        ingest,
        RecoverIngestion(ingest),
        ReadRawBatch(uow, selected_content),
        ResolveRawBatchReference(uow),
        TerminalizeCollection(uow),
        ReadRawCollectionPage(uow),
        ResolveRawCollectionReference(uow),
        store,
        runtime_mounted=True,
    )


__all__ = [
    "DatabaseApiMcpIngestionComposition",
    "DatabaseApiMcpIngestionGate",
    "SystemClock",
    "Uuid7Generator",
    "build_database_api_mcp_ingestion_composition",
]
