"""DRAFT V1 execution, pointer-only candidate, and result contracts for L4-M04."""

from __future__ import annotations

import math
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from .common import (
    Classification,
    Modality,
    OrganizationId,
    QueryText,
    SafeErrorV1,
    SearchPath,
    SemanticMode,
    Sha256,
    StrictContract,
    Text,
    VersionedRefV1,
)

FilterDimension = Literal[
    "ASSET",
    "DOCUMENT",
    "DOCUMENT_TYPE",
    "CLASSIFICATION",
    "SOURCE",
    "ROW_POLICY",
    "FIELD",
    "PURPOSE",
]
FilterProofState = Literal["SUPPORTED_PRE_RANK", "UNSUPPORTED", "UNPROVEN", "NOT_READY"]
ResultStatus = Literal[
    "SUCCEEDED",
    "NO_MATCH",
    "DENIED",
    "NOT_READY",
    "FAILED",
    "PROFILE_MISMATCH",
    "VISIBILITY_MISMATCH",
    "QUERY_INVALID",
    "TENANT_MISMATCH",
    "POLICY_FILTER_UNSUPPORTED",
    "INTEGRITY_MISMATCH",
    "DEADLINE_EXCEEDED",
    "BUDGET_EXHAUSTED",
    "CANCELLED",
]


def _unique(values: tuple[str, ...], name: str) -> tuple[str, ...]:
    if len(values) != len(set(values)):
        raise ValueError(f"{name} must be unique")
    return values


class SemanticBranchRefV1(StrictContract):
    step_id: Text
    modality: Modality
    necessity: Literal["REQUIRED", "OPTIONAL"]
    on_failure: Literal["FAIL_PLAN", "EMIT_PARTIAL_WARNING"]
    profile_root: Sha256

    @model_validator(mode="after")
    def coherent_failure(self) -> Self:
        expected = "FAIL_PLAN" if self.necessity == "REQUIRED" else "EMIT_PARTIAL_WARNING"
        if self.on_failure != expected:
            raise ValueError("necessity and on_failure disagree")
        return self


class SemanticQueryV1(StrictContract):
    text: QueryText
    query_checksum: Sha256


class AuthorizedSemanticContextV1(StrictContract):
    principal_id: Text
    organization_id: OrganizationId
    roles: tuple[Text, ...] = Field(min_length=1)
    purpose_code: Text
    policy: VersionedRefV1
    permitted_scope_keys: tuple[Text, ...] = Field(min_length=1, max_length=4)
    obligation_codes: tuple[Text, ...] = Field(default=(), max_length=32)

    @field_validator("roles", "permitted_scope_keys", "obligation_codes")
    @classmethod
    def unique_values(cls, values: tuple[str, ...], info: object) -> tuple[str, ...]:
        name = getattr(info, "field_name", "values")
        return _unique(values, str(name))


class CurrentSemanticBindingV1(StrictContract):
    mode: Literal["CURRENT"] = "CURRENT"
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256
    projection_version: int = Field(ge=1)


class PinnedSemanticBindingV1(StrictContract):
    mode: Literal["PINNED_MANIFEST"] = "PINNED_MANIFEST"
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    historical_access_reason: Text


SemanticBindingV1 = Annotated[
    CurrentSemanticBindingV1 | PinnedSemanticBindingV1, Field(discriminator="mode")
]


class EffectiveSemanticFilterV1(StrictContract):
    asset_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_types: tuple[Text, ...] = Field(default=(), max_length=32)
    classifications: tuple[Classification, ...] = Field(default=(), max_length=4)

    @field_validator("asset_ids", "document_ids", "document_types", "classifications")
    @classmethod
    def unique_filter_values(cls, values: tuple[str, ...], info: object) -> tuple[str, ...]:
        name = getattr(info, "field_name", "filter")
        return _unique(values, str(name))


class FilterProofV1(StrictContract):
    dimension: FilterDimension
    state: FilterProofState
    producer_contract_checksum: Sha256
    safe_detail_code: Text | None = None


class PreparationCapabilityV1(StrictContract):
    modality: Modality
    state: Literal["AVAILABLE", "DEGRADED", "NOT_READY", "UNSUPPORTED"]
    producer: VersionedRefV1
    profile_root: Sha256
    analyzer_root: Sha256 | None = None
    vocabulary_root: Sha256 | None = None
    model_id: Text | None = None
    model_revision: Text | None = None
    preprocessing_fingerprint: Sha256 | None = None
    dimension: Literal[1024] | None = None

    @model_validator(mode="after")
    def coherent_modality(self) -> Self:
        if self.modality == "LEXICAL":
            if self.analyzer_root is None or self.vocabulary_root is None:
                raise ValueError("lexical capability requires analyzer and vocabulary roots")
            if any(
                item is not None
                for item in (
                    self.model_id,
                    self.model_revision,
                    self.preprocessing_fingerprint,
                    self.dimension,
                )
            ):
                raise ValueError("lexical capability cannot carry dense metadata")
        else:
            if any(
                item is None
                for item in (
                    self.model_id,
                    self.model_revision,
                    self.preprocessing_fingerprint,
                    self.dimension,
                )
            ):
                raise ValueError("dense capability requires model metadata and dimension")
            if self.analyzer_root is not None or self.vocabulary_root is not None:
                raise ValueError("dense capability cannot carry lexical metadata")
        return self


class SemanticExecutionBudgetV1(StrictContract):
    candidate_depth: int = Field(ge=1, le=50)
    top_k: int = Field(ge=1, le=20)
    remaining_deadline_ms: int = Field(ge=1)
    max_transient_retries: int = Field(ge=0, le=2)
    requested_path: Literal["AUTO", "EXACT"]

    @model_validator(mode="after")
    def valid_depth(self) -> Self:
        if self.candidate_depth < self.top_k:
            raise ValueError("candidate_depth must be at least top_k")
        return self


class SemanticExecutionRequestV1(StrictContract):
    contract: Literal["data-platform.l4.m04.semantic-execution.v1"] = (
        "data-platform.l4.m04.semantic-execution.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    organization_id: OrganizationId
    plan_id: Text
    selected_mode: SemanticMode
    branches: tuple[SemanticBranchRefV1, ...] = Field(min_length=1, max_length=2)
    query: SemanticQueryV1
    authorization: AuthorizedSemanticContextV1
    binding: SemanticBindingV1
    effective_filter: EffectiveSemanticFilterV1 = Field(default_factory=EffectiveSemanticFilterV1)
    filter_proofs: tuple[FilterProofV1, ...] = Field(min_length=1, max_length=16)
    preparation_capabilities: tuple[PreparationCapabilityV1, ...] = Field(
        min_length=1, max_length=2
    )
    budget: SemanticExecutionBudgetV1
    planner_warning_codes: tuple[Text, ...] = Field(default=(), max_length=16)

    @model_validator(mode="after")
    def coherent_context(self) -> Self:
        if self.organization_id != self.authorization.organization_id:
            raise ValueError("request and authorization organizations differ")
        if self.organization_id != self.binding.organization_id:
            raise ValueError("request and binding organizations differ")
        if self.binding.scope_key not in self.authorization.permitted_scope_keys:
            raise ValueError("binding scope is not authorized")
        expected = {"LEXICAL"} if self.selected_mode == "LEXICAL" else {"DENSE"}
        if self.selected_mode == "HYBRID":
            expected = {"LEXICAL", "DENSE"}
        branch_modalities = [branch.modality for branch in self.branches]
        capability_modalities = [item.modality for item in self.preparation_capabilities]
        if set(branch_modalities) != expected or len(branch_modalities) != len(expected):
            raise ValueError("branches do not match selected mode")
        if set(capability_modalities) != expected or len(capability_modalities) != len(expected):
            raise ValueError("preparation capabilities do not match selected mode")
        profiles = {item.modality: item.profile_root for item in self.preparation_capabilities}
        if any(profiles[branch.modality] != branch.profile_root for branch in self.branches):
            raise ValueError("branch and preparation profiles differ")
        dimensions = [item.dimension for item in self.filter_proofs]
        if len(dimensions) != len(set(dimensions)):
            raise ValueError("filter proof dimensions must be unique")
        return self


class EvidencePointerV1(StrictContract):
    citation_map_id: Text
    citation_map_version: int = Field(ge=1)
    citation_checksum: Sha256
    evidence_reference_ids: tuple[Text, ...] = Field(min_length=1)

    @field_validator("evidence_reference_ids")
    @classmethod
    def unique_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique(values, "evidence_reference_ids")


class HydratedSegmentV1(StrictContract):
    """One quotable span of the masked chunk rendering (Unicode code points)."""

    start_cp: int = Field(ge=0)
    end_cp_exclusive: int = Field(ge=1)
    kind: Literal["SOURCE", "MASK_TOKEN"]
    source_span_ref: Text
    text: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def exact_span(self) -> Self:
        if self.end_cp_exclusive - self.start_cp != len(self.text):
            raise ValueError("segment text length differs from its code-point span")
        return self


class HydratedContentV1(StrictContract):
    """Owner-published masked source spans of the candidate's exact citation map (L3-M02)."""

    producer_contract: Literal["data-platform.l3.m02.chunk-content.v1"] = (
        "data-platform.l3.m02.chunk-content.v1"
    )
    text_checksum: Sha256
    rendered_length_cp: int = Field(ge=0)
    citation_checksum: Sha256
    segments: tuple[HydratedSegmentV1, ...] = Field(min_length=1, max_length=10_000)
    truncated: bool = False


class SemanticCandidateV1(StrictContract):
    organization_id: OrganizationId
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    profile_root: Sha256
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    membership_state: Literal["CURRENT", "HISTORICAL"]
    classification: Classification
    asset_id: Text | None = None
    document_id: Text | None = None
    document_type: Text | None = None
    citation: EvidencePointerV1
    lexical_rank: int | None = Field(default=None, ge=1, le=50)
    lexical_score: float | None = None
    lexical_search_path: SearchPath | None = None
    dense_rank: int | None = Field(default=None, ge=1, le=50)
    dense_score: float | None = None
    dense_search_path: SearchPath | None = None
    fused_rank: int | None = Field(default=None, ge=1, le=20)
    fused_score: float | None = Field(default=None, gt=0)
    fusion_owner: Literal["L4_M04_RRF_V1"] | None = None
    hydration_status: Literal["POINTER_ONLY", "HYDRATED"] = "POINTER_ONLY"
    content: HydratedContentV1 | None = None

    @model_validator(mode="after")
    def coherent_hydration(self) -> Self:
        if (self.hydration_status == "HYDRATED") != (self.content is not None):
            raise ValueError("only a hydrated candidate carries content")
        if self.content is not None and (
            self.content.citation_checksum != self.citation.citation_checksum
        ):
            raise ValueError("hydrated content belongs to another citation map")
        return self

    @model_validator(mode="after")
    def coherent_scores(self) -> Self:
        lexical = (self.lexical_rank, self.lexical_score, self.lexical_search_path)
        dense = (self.dense_rank, self.dense_score, self.dense_search_path)
        fused = (self.fused_rank, self.fused_score, self.fusion_owner)
        if not (
            all(item is not None for item in lexical) or all(item is not None for item in dense)
        ):
            raise ValueError("candidate requires one complete modality score")
        if any(item is not None for item in lexical) and not all(
            item is not None for item in lexical
        ):
            raise ValueError("lexical score fields must be all present or absent")
        if any(item is not None for item in dense) and not all(item is not None for item in dense):
            raise ValueError("dense score fields must be all present or absent")
        if any(item is not None for item in fused) and not all(item is not None for item in fused):
            raise ValueError("fusion fields must be all present or absent")
        for score in (self.lexical_score, self.dense_score, self.fused_score):
            if score is not None and not math.isfinite(score):
                raise ValueError("scores must be finite")
        return self

    @property
    def identity(self) -> tuple[str, str, str, int, str, str, int]:
        return (
            self.organization_id,
            self.scope_key,
            self.manifest_id,
            self.manifest_version,
            self.profile_root,
            self.chunk_id,
            self.chunk_version,
        )


class BranchOutcomeV1(StrictContract):
    modality: Modality
    status: Literal[
        "OK",
        "DENIED",
        "NOT_READY",
        "FAILED",
        "PROFILE_MISMATCH",
        "VISIBILITY_MISMATCH",
        "QUERY_INVALID",
        "INTEGRITY_MISMATCH",
        "DEADLINE_EXCEEDED",
    ]
    attempt_count: int = Field(ge=0, le=3)
    search_call_count: int = Field(ge=0, le=3)
    search_path: SearchPath | None = None
    safe_code: str | None = Field(default=None, pattern=r"^L4-M04-[A-Z0-9-]+$")


class FusionProofV1(StrictContract):
    owner: Literal["L4_M04_RRF_V1"] = "L4_M04_RRF_V1"
    algorithm: Literal["RECIPROCAL_RANK_FUSION"] = "RECIPROCAL_RANK_FUSION"
    k: Literal[60] = 60
    applied_once: Literal[True] = True
    tie_break: Literal["CHUNK_ID_ASC"] = "CHUNK_ID_ASC"


class SafeMetricsV1(StrictContract):
    total_latency_ms: int = Field(ge=0)
    preparation_latency_ms: int = Field(ge=0)
    search_latency_ms: int = Field(ge=0)
    fusion_latency_ms: int = Field(ge=0)


class SemanticRetrievalResultV1(StrictContract):
    contract: Literal["data-platform.l4.m04.semantic-result.v1"] = (
        "data-platform.l4.m04.semantic-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    organization_id: OrganizationId
    plan_id: Text
    status: ResultStatus
    requested_mode: SemanticMode
    executed_mode: SemanticMode
    policy_checksum: Sha256
    binding_ref: Text
    profile_roots: tuple[Sha256, ...] = Field(min_length=1, max_length=2)
    candidates: tuple[SemanticCandidateV1, ...] = Field(default=(), max_length=20)
    branch_outcomes: tuple[BranchOutcomeV1, ...] = Field(min_length=1, max_length=2)
    fusion: FusionProofV1 | None = None
    search_call_count: int = Field(ge=0, le=6)
    warning_codes: tuple[str, ...] = Field(default=(), max_length=16)
    error: SafeErrorV1 | None = None
    safe_metrics: SafeMetricsV1 | None = None

    @model_validator(mode="after")
    def coherent_result(self) -> Self:
        if self.status == "SUCCEEDED":
            if not self.candidates or self.error is not None:
                raise ValueError("success requires candidates and no error")
        elif self.status == "NO_MATCH":
            if self.candidates or self.error is not None:
                raise ValueError("no-match requires no candidates and no error")
        elif self.candidates or self.error is None:
            raise ValueError("failure requires no candidates and one safe error")
        if self.executed_mode == "HYBRID":
            if self.fusion is None or len(self.branch_outcomes) != 2:
                raise ValueError("hybrid result requires two branches and fusion proof")
            if self.status == "SUCCEEDED" and any(
                item.fused_rank is None for item in self.candidates
            ):
                raise ValueError("hybrid candidates require fused ranks")
        elif self.fusion is not None or any(
            item.fused_rank is not None for item in self.candidates
        ):
            raise ValueError("non-hybrid result cannot carry fusion")
        identities = [item.identity for item in self.candidates]
        if len(identities) != len(set(identities)):
            raise ValueError("candidate identities must be unique")
        if (
            self.executed_mode == "HYBRID"
            and self.status == "SUCCEEDED"
            and [item.fused_rank for item in self.candidates]
            != list(range(1, len(self.candidates) + 1))
        ):
            raise ValueError("fused ranks must be dense and ordered")
        if self.search_call_count != sum(item.search_call_count for item in self.branch_outcomes):
            raise ValueError("search call count differs from branch outcomes")
        return self


__all__ = [name for name in globals() if name.endswith("V1") and not name.startswith("_")]
