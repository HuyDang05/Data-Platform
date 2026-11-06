"""Exact sealed normalization batch contracts for downstream consumers."""

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2.processing_workflow.public.v2.references import ExactRefV1

from ..v1.common import OutputKind
from ..v1.outputs import NormalizedOutputV1


class OutputKindCountV2(StrictContract):
    output_kind: OutputKind
    count: int = Field(ge=0)


class NormalizationBatchReferenceV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["NORMALIZATION_BATCH_REFERENCE"] = "NORMALIZATION_BATCH_REFERENCE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    state: Literal["SEALED"] = "SEALED"
    output_count: int = Field(ge=0)
    counts: tuple[OutputKindCountV2, ...]
    root_checksum: Sha256
    terminal_checkpoint: ExactRefV1

    @model_validator(mode="after")
    def exact_counts_and_owner(self) -> Self:
        kinds = [item.output_kind for item in self.counts]
        if len(set(kinds)) != len(kinds):
            raise ValueError("output kind counts must be unique")
        if sum(item.count for item in self.counts) != self.output_count:
            raise ValueError("output kind counts must equal output_count")
        if (
            self.terminal_checkpoint.owner != "L2-M04"
            or self.terminal_checkpoint.organization_id != self.organization_id
        ):
            raise ValueError("terminal checkpoint must be an exact M04 reference")
        return self


class NormalizationBatchPageV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["NORMALIZATION_BATCH_PAGE"] = "NORMALIZATION_BATCH_PAGE"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: UUID
    batch_version: int = Field(ge=1)
    root_checksum: Sha256
    page_number: int = Field(ge=1)
    outputs: tuple[NormalizedOutputV1, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256


__all__ = [
    "NormalizationBatchPageV2",
    "NormalizationBatchReferenceV2",
    "OutputKindCountV2",
]
