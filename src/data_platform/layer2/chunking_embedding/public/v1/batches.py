"""Chunk set and paginated read contracts."""

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from .common import ExactRefV1, SetState, Sha256, StrictContract


class StateCountV1(StrictContract):
    state: str = Field(min_length=1, max_length=64)
    count: int = Field(ge=0)


class CoverageSummaryV1(StrictContract):
    primary_coverage_bp: int | None = Field(default=None, ge=0, le=10000)
    citation_coverage_bp: int | None = Field(default=None, ge=0, le=10000)
    metric_state: Literal["MEASURED", "NOT_APPLICABLE"]
    reason: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def valid_measurement(self) -> Self:
        if self.metric_state == "NOT_APPLICABLE":
            if self.reason is None:
                raise ValueError("NOT_APPLICABLE metrics require a reason")
            if self.primary_coverage_bp is not None or self.citation_coverage_bp is not None:
                raise ValueError("NOT_APPLICABLE metrics cannot invent coverage")
        elif self.primary_coverage_bp is None or self.citation_coverage_bp is None:
            raise ValueError("measured coverage requires both values")
        return self


class ChunkSetManifestV1(StrictContract):
    contract: Literal["data-platform.l2.m07.chunk-set-manifest.v1"] = (
        "data-platform.l2.m07.chunk-set-manifest.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    chunk_set_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    session_id: UUID
    source_roots: tuple[Sha256, ...] = Field(min_length=1)
    chunk_policy_ref: ExactRefV1
    embedding_profile_ref: ExactRefV1
    ordered_chunks_ref: ExactRefV1
    chunk_count: int = Field(ge=0)
    content_counts: tuple[StateCountV1, ...]
    embedding_counts: tuple[StateCountV1, ...]
    coverage: CoverageSummaryV1
    skipped_elements_ref: ExactRefV1 | None = None
    supersession_map_ref: ExactRefV1 | None = None
    state: SetState
    collection_root: Sha256
    terminal_checkpoint_ref: ExactRefV1 | None = None
    staging_receipt_ref: ExactRefV1 | None = None

    @model_validator(mode="after")
    def counts_and_commit(self) -> Self:
        if sum(item.count for item in self.content_counts) != self.chunk_count:
            raise ValueError("content counts must equal chunk_count")
        if self.state == SetState.COMMITTED and (
            self.terminal_checkpoint_ref is None or self.staging_receipt_ref is None
        ):
            raise ValueError("committed sets require checkpoint and staging receipt")
        return self


class ChunkPageV1(StrictContract):
    contract: Literal["data-platform.l2.m07.chunk-page.v1"] = "data-platform.l2.m07.chunk-page.v1"
    organization_id: str = Field(min_length=1, max_length=64)
    chunk_set_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    collection_root: Sha256
    items: tuple[ExactRefV1, ...] = Field(max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    page_checksum: Sha256


__all__ = ["ChunkPageV1", "ChunkSetManifestV1", "CoverageSummaryV1", "StateCountV1"]
