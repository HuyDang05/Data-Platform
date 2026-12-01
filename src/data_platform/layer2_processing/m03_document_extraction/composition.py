"""Capability-gated module-local composition for L2-M03."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from uuid6 import uuid7

from data_platform.layer1_integration.contracts.v2 import PublishedFileAssetReaderV2
from data_platform.layer2_processing.m03_document_extraction.application import (
    ConsumeStep,
    ExtractionReferenceProjection,
    ExtractNextUnit,
    MaterializeFile,
    ResolveExtractionBatchReference,
    RouteFile,
)
from data_platform.layer2_processing.m03_document_extraction.infrastructure.content import (
    build_local_content_store,
)
from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers import (
    IsolatedParserRunner,
)
from data_platform.layer2_processing.m03_document_extraction.ports import (
    ExtractionContentStore,
    ParserRegistry,
    UnitOfWorkFactory,
)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class Uuid7Generator:
    def new(self) -> UUID:
        return uuid7()


@dataclass(frozen=True, slots=True)
class DocumentExtractionGate:
    contract_bridge_passed: bool
    file_reader_v2_enabled: bool
    runtime_enabled: bool
    checkpoint_approved: bool
    profile: Literal["development", "checkpoint", "production", "production_like"]


@dataclass(frozen=True, slots=True)
class DocumentExtractionComposition:
    consume_step: ConsumeStep
    materialize_file: MaterializeFile
    route_file: RouteFile
    extract_next_unit: ExtractNextUnit
    resolve_extraction_batch_reference: ResolveExtractionBatchReference | None = None
    runtime_mounted: bool = False


def build_document_extraction_composition(
    gate: DocumentExtractionGate,
    *,
    reader: PublishedFileAssetReaderV2,
    parsers: ParserRegistry,
    uow: UnitOfWorkFactory,
    content: ExtractionContentStore | None = None,
    local_content_root: Path | None = None,
    reference_projection: ExtractionReferenceProjection | None = None,
) -> DocumentExtractionComposition:
    if not gate.contract_bridge_passed or not gate.file_reader_v2_enabled:
        raise ValueError("M03 requires the reviewed Layer 1 file-reader v2 bridge")
    if not gate.runtime_enabled or not gate.checkpoint_approved:
        raise ValueError("M03 runtime requires explicit CP-L2-01 approval")
    selected = content
    if selected is None:
        if local_content_root is None:
            raise ValueError("an M03 content adapter is required")
        selected = build_local_content_store(gate.profile, local_content_root)
    return DocumentExtractionComposition(
        consume_step=ConsumeStep(uow, SystemClock(), Uuid7Generator()),
        materialize_file=MaterializeFile(reader, selected),
        route_file=RouteFile(selected, parsers),
        extract_next_unit=ExtractNextUnit(parsers, IsolatedParserRunner()),
        resolve_extraction_batch_reference=(
            None
            if reference_projection is None
            else ResolveExtractionBatchReference(reference_projection)
        ),
        runtime_mounted=True,
    )


__all__ = [
    "DocumentExtractionComposition",
    "DocumentExtractionGate",
    "SystemClock",
    "Uuid7Generator",
    "build_document_extraction_composition",
]
