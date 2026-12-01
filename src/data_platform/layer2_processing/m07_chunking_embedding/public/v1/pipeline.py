"""Contracts of the end-to-end M07 step, embedding sets and evaluation search."""

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ModuleInputBundleV1

from .common import ExecutionKind, InputMode, Sha256, StrictContract


class M07ChunkStepCommandV1(StrictContract):
    """One M01 step translated into an exact, role-bound M07 command."""

    contract: Literal["data-platform.l2.m07.chunk-step-command.v1"] = (
        "data-platform.l2.m07.chunk-step-command.v1"
    )
    command_id: UUID
    input_bundle: ModuleInputBundleV1
    input_mode: InputMode
    fencing_token: int = Field(ge=1)
    idempotency_key: Sha256
    effect_key: Sha256
    deadline_at: datetime

    @field_validator("deadline_at")
    @classmethod
    def aware_deadline(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("deadline_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def required_roles(self) -> Self:
        roles = {item.role.value for item in self.input_bundle.inputs}
        required = {"NORMALIZATION_BATCH", "CHUNK_POLICY", "EMBEDDING_PROFILE"}
        if self.input_mode == InputMode.SEMANTIC_TEXT:
            required.add("SEMANTIC_BATCH")
        missing = required - roles
        if missing:
            raise ValueError(f"M07 step is missing exact inputs: {sorted(missing)}")
        return self


class M07ChunkSetResultV1(StrictContract):
    """The sealed output of one step: an immutable, content-addressed chunk set."""

    contract: Literal["data-platform.l2.m07.chunk-set-result.v1"] = (
        "data-platform.l2.m07.chunk-set-result.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    chunk_set_id: UUID
    collection_root: Sha256
    input_mode: InputMode
    chunk_count: int = Field(ge=0)
    excluded_count: int = Field(ge=0)
    created: bool


class EmbeddingSetDescriptorV1(StrictContract):
    """A sealed set of vectors for the current chunk corpus under one pinned profile."""

    contract: Literal["data-platform.l2.m07.embedding-set.v1"] = (
        "data-platform.l2.m07.embedding-set.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    embedding_set_id: UUID
    execution_kind: ExecutionKind
    profile_id: str = Field(min_length=1, max_length=128)
    profile_fingerprint: Sha256
    representation: Literal["SPARSE_BM25", "DENSE_FLOAT32_L2"]
    dimension: int = Field(ge=1)
    chunk_set_ids: tuple[UUID, ...] = Field(max_length=10_000)
    vector_count: int = Field(ge=0)
    collection_root: Sha256
    sealed_at: datetime


class ChunkSearchRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    query: str = Field(min_length=1, max_length=1_000)
    mode: Literal["LEXICAL", "DENSE", "HYBRID"] = "LEXICAL"
    limit: int = Field(default=10, ge=1, le=50)


class ChunkSearchHitV1(StrictContract):
    rank: int = Field(ge=1)
    chunk_id: Sha256
    chunk_set_id: UUID
    score: float
    lexical_score: float | None = None
    dense_score: float | None = None
    matched_terms: tuple[str, ...] = ()


class ChunkSearchResultV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    query: str
    mode: Literal["LEXICAL", "DENSE", "HYBRID"]
    available_modes: tuple[str, ...]
    embedding_set_ids: tuple[UUID, ...]
    hits: tuple[ChunkSearchHitV1, ...]
    unknown_terms: tuple[str, ...] = ()
    reason: str | None = None


__all__ = [
    "ChunkSearchHitV1",
    "ChunkSearchRequestV1",
    "ChunkSearchResultV1",
    "EmbeddingSetDescriptorV1",
    "M07ChunkSetResultV1",
    "M07ChunkStepCommandV1",
]
