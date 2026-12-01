"""Immutable chunk and embedding policy contracts."""

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import ExactRefV1, ExecutionKind, InputMode, Sha256, StrictContract


class ChunkPolicyV1(StrictContract):
    contract: Literal["data-platform.l2.m07.chunk-policy.v1"] = (
        "data-platform.l2.m07.chunk-policy.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    policy_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    checksum: Sha256
    input_mode: InputMode = InputMode.DOCUMENT_TEXT
    tokenizer_ref: ExactRefV1
    min_tokens: Literal[200] = 200
    target_tokens: Literal[500] = 500
    hard_max_tokens: Literal[700] = 700
    overlap_tokens: int = Field(default=64, ge=0, le=64)
    boundary_rules_ref: ExactRefV1
    dependency_rules_ref: ExactRefV1
    low_value_rules_ref: ExactRefV1
    table_linearization_version: str = Field(min_length=1, max_length=32)
    record_serialization_ref: ExactRefV1 | None = None
    render_profile_ref: ExactRefV1
    masking_policy_ref: ExactRefV1
    access_policy_ref: ExactRefV1
    max_repack_passes: Literal[2] = 2

    @model_validator(mode="after")
    def exact_policy(self) -> Self:
        refs = (
            self.tokenizer_ref,
            self.boundary_rules_ref,
            self.dependency_rules_ref,
            self.low_value_rules_ref,
            self.render_profile_ref,
            self.masking_policy_ref,
            self.access_policy_ref,
        )
        if any(ref.organization_id != self.organization_id for ref in refs):
            raise ValueError("policy references must belong to the same organization")
        if self.input_mode == InputMode.RECORD_TEXT and self.record_serialization_ref is None:
            raise ValueError("RECORD_TEXT requires a versioned serialization assignment")
        if self.record_serialization_ref and (
            self.record_serialization_ref.organization_id != self.organization_id
        ):
            raise ValueError("record serialization organization mismatch")
        return self


class EmbeddingProfileV1(StrictContract):
    contract: Literal["data-platform.l2.m07.embedding-profile.v1"] = (
        "data-platform.l2.m07.embedding-profile.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    profile_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    profile_root: Sha256
    provider_id: str = Field(min_length=1, max_length=128)
    execution_kind: ExecutionKind
    model_id: str = Field(min_length=1, max_length=256)
    immutable_revision: str | None = Field(default=None, min_length=1, max_length=256)
    model_content_digest: Sha256 | None = None
    tokenizer_ref: ExactRefV1
    dimension: int = Field(gt=0)
    max_input_tokens: int = Field(gt=0)
    max_batch_items: int = Field(gt=0, le=32)
    max_batch_tokens: int = Field(gt=0)
    max_request_bytes: int = Field(gt=0)
    pooling: str = Field(min_length=1, max_length=64)
    normalization: Literal["L2"] = "L2"
    metric: Literal["COSINE"] = "COSINE"
    dtype: Literal["FLOAT32_LE"] = "FLOAT32_LE"
    query_prefix: str = Field(default="", max_length=1024)
    document_prefix: str = Field(default="", max_length=1024)
    language_support: tuple[str, ...] = ()
    preprocessing_version: str = Field(min_length=1, max_length=64)
    inference_runtime_ref: ExactRefV1
    device_settings_root: Sha256 | None = None
    determinism_settings_root: Sha256 | None = None
    timeout_seconds: Literal[60] = 60
    access_policy_ref: ExactRefV1

    @model_validator(mode="after")
    def pinned_profile(self) -> Self:
        if self.immutable_revision is None and self.model_content_digest is None:
            raise ValueError("embedding model requires immutable revision or content digest")
        if any(
            ref.organization_id != self.organization_id
            for ref in (self.tokenizer_ref, self.inference_runtime_ref, self.access_policy_ref)
        ):
            raise ValueError("embedding profile references must belong to one organization")
        return self


__all__ = ["ChunkPolicyV1", "EmbeddingProfileV1"]
