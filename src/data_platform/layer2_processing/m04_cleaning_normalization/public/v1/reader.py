"""Complete-only public normalized batch reader."""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1

from .common import OutputKind
from .outputs import NormalizedOutputV1


class NormalizationBatchReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["NORMALIZATION_BATCH_REFERENCE"] = "NORMALIZATION_BATCH_REFERENCE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    output_kind: OutputKind
    output_count: int = Field(ge=0)
    root_checksum: Sha256
    terminal_checkpoint_id: UUID


class NormalizationBatchResolveRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["RESOLVE_NORMALIZATION_BATCH"] = "RESOLVE_NORMALIZATION_BATCH"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M05"] = "L2-M05"
    artifact: ImmutableArtifactReferenceV1


class NormalizationBatchReferenceResolverV1(Protocol):
    def resolve(
        self, request: NormalizationBatchResolveRequestV1
    ) -> NormalizationBatchReferenceV1: ...


class NormalizationBatchReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["READ_NORMALIZATION_BATCH"] = "READ_NORMALIZATION_BATCH"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M05", "L2-M06", "L2-M07", "L2-M08", "L3-M01", "L5-MANAGEMENT"]
    batch_id: UUID
    root_checksum: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    page_size: int = Field(default=100, ge=1, le=500)


class NormalizationBatchPageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["NORMALIZATION_BATCH_PAGE"] = "NORMALIZATION_BATCH_PAGE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    root_checksum: Sha256
    outputs: tuple[NormalizedOutputV1, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256


class NormalizationBatchReaderV1(Protocol):
    def read_page(self, request: NormalizationBatchReadRequestV1) -> NormalizationBatchPageV1: ...


__all__ = [
    "NormalizationBatchPageV1",
    "NormalizationBatchReadRequestV1",
    "NormalizationBatchReaderV1",
    "NormalizationBatchReferenceResolverV1",
    "NormalizationBatchReferenceV1",
    "NormalizationBatchResolveRequestV1",
]
