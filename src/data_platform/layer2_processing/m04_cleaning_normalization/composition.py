"""Capability-gated module-local composition for L2-M04."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from uuid6 import uuid7

from data_platform.layer2_processing.m04_cleaning_normalization.application import (
    ConsumeStep,
    NormalizeNextUnit,
    ReadNormalizedPage,
    RecoverNormalization,
    ResolveInput,
    ResolveNormalizationBatchReference,
    SealBatch,
)
from data_platform.layer2_processing.m04_cleaning_normalization.application.queries.read_chunking_input_v2 import (
    ReadChunkingInput,
)
from data_platform.layer2_processing.m04_cleaning_normalization.application.queries.read_curated_batch_v2 import (
    ReadCuratedBatchPage,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.content import (
    build_local_content_store,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    NormalizationContentStore,
    UnitOfWorkFactory,
)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class Uuid7Generator:
    def new(self) -> UUID:
        return uuid7()


@dataclass(frozen=True, slots=True)
class CleaningNormalizationGate:
    contract_checkpoint_passed: bool
    runtime_enabled: bool
    checkpoint_approved: bool
    profile: Literal["development", "checkpoint", "production", "production_like"]


@dataclass(frozen=True, slots=True)
class CleaningNormalizationComposition:
    consume_step: ConsumeStep
    resolve_input: ResolveInput
    normalize_next_unit: NormalizeNextUnit
    seal_batch: SealBatch
    recover_normalization: RecoverNormalization
    read_normalized_page: ReadNormalizedPage
    resolve_normalization_batch_reference: ResolveNormalizationBatchReference
    store: object | None
    content: NormalizationContentStore
    runtime_mounted: bool = False
    #: Ordered M07 chunking view (documents) over the sealed batch pages.
    read_chunking_input: ReadChunkingInput | None = None
    #: ``NormalizationBatchReaderV2`` for L3-M01 (sealed pages + M04 curated bindings).
    read_curated_batch: ReadCuratedBatchPage | None = None


def build_cleaning_normalization_composition(
    gate: CleaningNormalizationGate,
    *,
    local_content_root: Path | None = None,
    content: NormalizationContentStore | None = None,
    uow_factory: UnitOfWorkFactory | None = None,
) -> CleaningNormalizationComposition:
    if not gate.contract_checkpoint_passed:
        raise ValueError("L2-M04 contract checkpoint is required")
    if not gate.runtime_enabled or not gate.checkpoint_approved:
        raise ValueError("L2-M04 runtime requires explicit capability approval")
    selected_content = content
    if selected_content is None:
        if local_content_root is None:
            raise ValueError("an M04 content adapter is required")
        selected_content = build_local_content_store(gate.profile, local_content_root)
    factory = uow_factory or InMemoryUnitOfWorkFactory()
    bind_page_content = getattr(factory, "bind_page_content", None)
    if callable(bind_page_content):
        bind_page_content(selected_content)
    return CleaningNormalizationComposition(
        consume_step=ConsumeStep(factory, SystemClock(), Uuid7Generator()),
        resolve_input=ResolveInput(),
        normalize_next_unit=NormalizeNextUnit(factory, selected_content),
        seal_batch=SealBatch(factory),
        recover_normalization=RecoverNormalization(factory),
        read_normalized_page=ReadNormalizedPage(factory),
        resolve_normalization_batch_reference=ResolveNormalizationBatchReference(factory),
        store=getattr(factory, "store", None),
        content=selected_content,
        runtime_mounted=True,
        read_chunking_input=ReadChunkingInput(factory),
        read_curated_batch=ReadCuratedBatchPage(ReadNormalizedPage(factory)),
    )


__all__ = [
    "CleaningNormalizationComposition",
    "CleaningNormalizationGate",
    "SystemClock",
    "Uuid7Generator",
    "build_cleaning_normalization_composition",
]
