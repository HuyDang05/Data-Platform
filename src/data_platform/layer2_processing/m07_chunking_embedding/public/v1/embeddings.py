"""Embedding request, result and descriptor contracts."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from .common import ErrorCode, ExactRefV1, ExecutionKind, Sha256, StrictContract
from .vectors import VectorShardReferenceV1


class EmbeddingResultState(StrEnum):
    EMBEDDED = "EMBEDDED"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"


class EmbeddingBatchItemV1(StrictContract):
    item_id: str = Field(min_length=1, max_length=128)
    chunk_ref: ExactRefV1
    input_hash: Sha256
    prepared_text_ref: str = Field(min_length=1, max_length=1024)
    prepared_token_count: int = Field(gt=0)
    prepared_byte_count: int = Field(gt=0)


class EmbeddingBatchRequestV1(StrictContract):
    contract: Literal["data-platform.l2.m07.embedding-batch-request.v1"] = (
        "data-platform.l2.m07.embedding-batch-request.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    request_id: UUID
    profile_ref: ExactRefV1
    access_attestation_ref: ExactRefV1
    items: tuple[EmbeddingBatchItemV1, ...] = Field(min_length=1, max_length=32)
    deadline: datetime
    budget_ref: ExactRefV1

    @field_validator("deadline")
    @classmethod
    def aware_deadline(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("embedding deadline must be timezone-aware")
        return value.astimezone(UTC)


class EmbeddingResponseItemV1(StrictContract):
    item_id: str = Field(min_length=1, max_length=128)
    state: Literal["VECTOR", "TRANSIENT_FAILURE", "PERMANENT_FAILURE"]
    vector_payload_ref: str | None = Field(default=None, min_length=1, max_length=1024)
    vector_payload_checksum: Sha256 | None = None
    error_code: str | None = Field(default=None, min_length=1, max_length=128)


class EmbeddingBatchResponseV1(StrictContract):
    contract: Literal["data-platform.l2.m07.embedding-batch-response.v1"] = (
        "data-platform.l2.m07.embedding-batch-response.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    request_id: UUID
    actual_profile_fingerprint: Sha256
    items: tuple[EmbeddingResponseItemV1, ...] = Field(max_length=32)
    usage_ref: ExactRefV1


class EmbeddingDescriptorV1(StrictContract):
    contract: Literal["data-platform.l2.m07.embedding-descriptor.v1"] = (
        "data-platform.l2.m07.embedding-descriptor.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    artifact_id: Sha256
    version: int = Field(ge=1)
    chunk_ref: ExactRefV1
    embedding_profile_ref: ExactRefV1
    provider_id: str = Field(min_length=1, max_length=128)
    model_id: str = Field(min_length=1, max_length=256)
    model_revision: str | None = Field(default=None, min_length=1, max_length=256)
    model_digest: Sha256 | None = None
    revision_assurance: Literal["IMMUTABLE_REVISION", "CONTENT_DIGEST", "TEST_FIXTURE"]
    tokenizer_ref: ExactRefV1
    preprocessing_ref: ExactRefV1
    linearization_ref: ExactRefV1
    masking_policy_ref: ExactRefV1
    language_codes: tuple[str, ...] = ()
    input_hash: Sha256
    vector_ref: VectorShardReferenceV1
    row_index: int = Field(ge=0, le=255)
    row_checksum: Sha256
    vector_checksum: Sha256
    dimension: int = Field(gt=0)
    dtype: Literal["FLOAT32_LE"] = "FLOAT32_LE"
    distance_metric: Literal["COSINE"] = "COSINE"
    normalization: Literal["L2"] = "L2"
    generated_at: datetime
    invocation_ref: ExactRefV1 | None = None
    cache_origin_ref: ExactRefV1 | None = None
    execution_kind: ExecutionKind
    content_checksum: Sha256

    @field_validator("generated_at")
    @classmethod
    def aware_generated_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must be timezone-aware")
        return value.astimezone(UTC)


class EmbeddingResultV1(StrictContract):
    contract: Literal["data-platform.l2.m07.embedding-result.v1"] = (
        "data-platform.l2.m07.embedding-result.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    item_id: str = Field(min_length=1, max_length=128)
    state: EmbeddingResultState
    descriptor_ref: ExactRefV1 | None = None
    reason_code: str | None = Field(default=None, min_length=1, max_length=128)
    policy_ref: ExactRefV1 | None = None
    error_code: ErrorCode | None = None
    retryable: bool = False
    invocation_ref: ExactRefV1 | None = None

    @model_validator(mode="after")
    def closed_result(self) -> Self:
        if self.state == EmbeddingResultState.EMBEDDED:
            if self.descriptor_ref is None:
                raise ValueError("embedded result requires descriptor")
        elif self.state == EmbeddingResultState.SKIPPED:
            if self.reason_code is None or self.policy_ref is None:
                raise ValueError("skipped result requires reason and policy")
        elif self.error_code is None:
            raise ValueError("failed result requires an error code")
        return self


__all__ = [
    "EmbeddingBatchItemV1",
    "EmbeddingBatchRequestV1",
    "EmbeddingBatchResponseV1",
    "EmbeddingDescriptorV1",
    "EmbeddingResponseItemV1",
    "EmbeddingResultState",
    "EmbeddingResultV1",
]
