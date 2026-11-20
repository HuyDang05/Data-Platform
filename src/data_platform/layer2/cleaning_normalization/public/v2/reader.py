"""Exact normalization and durable evidence reader protocols."""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract

from .evidence import EvidenceReadRequestV1, EvidenceReadResponseV1
from .outputs import (
    NormalizationBatchPageV2,
    NormalizationBatchReferenceV2,
    NormalizedChunkingElementV2,
)


class NormalizationBatchResolveRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["RESOLVE_NORMALIZATION_BATCH"] = "RESOLVE_NORMALIZATION_BATCH"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M05", "L2-M06", "L2-M07", "L2-M08", "L3-M01"]
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256


class NormalizationBatchReadRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["READ_NORMALIZATION_BATCH"] = "READ_NORMALIZATION_BATCH"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M05", "L2-M06", "L2-M07", "L2-M08", "L3-M01"]
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    page_size: int = Field(default=100, ge=1, le=500)


class NormalizationBatchReferenceResolverV2(Protocol):
    def resolve(
        self, request: NormalizationBatchResolveRequestV2
    ) -> NormalizationBatchReferenceV2: ...


class NormalizationBatchReaderV2(Protocol):
    def read_page(self, request: NormalizationBatchReadRequestV2) -> NormalizationBatchPageV2: ...


class EvidenceReaderV1(Protocol):
    def read(self, request: EvidenceReadRequestV1) -> EvidenceReadResponseV1: ...


class ChunkingInputReadRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["READ_NORMALIZATION_CHUNKING_INPUT"] = "READ_NORMALIZATION_CHUNKING_INPUT"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    page_size: int = Field(default=100, ge=1, le=500)


class ChunkingInputPageV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    elements: tuple[NormalizedChunkingElementV2, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256


class ChunkingInputReaderV2(Protocol):
    def read_chunking_page(self, request: ChunkingInputReadRequestV2) -> ChunkingInputPageV2: ...


__all__ = [
    "ChunkingInputPageV2",
    "ChunkingInputReadRequestV2",
    "ChunkingInputReaderV2",
    "EvidenceReaderV1",
    "NormalizationBatchReadRequestV2",
    "NormalizationBatchReaderV2",
    "NormalizationBatchReferenceResolverV2",
    "NormalizationBatchResolveRequestV2",
]
