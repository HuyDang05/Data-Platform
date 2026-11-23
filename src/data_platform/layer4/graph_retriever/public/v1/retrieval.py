"""DRAFT V1 execution and result contracts for L4-M05."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from .common import (
    Direction,
    EntityType,
    EvidenceCompleteness,
    MembershipState,
    OrganizationId,
    RelationType,
    SafeErrorV1,
    Sha256,
    StrictContract,
    Text,
    TraversalOrientation,
    VersionedRefV1,
)

FilterDimension = Literal[
    "ORGANIZATION",
    "SCOPE",
    "ENTITY_TYPE",
    "RELATION_TYPE",
    "DIRECTION",
    "ASSET",
    "SOURCE",
    "DOCUMENT",
    "DOCUMENT_TYPE",
    "CLASSIFICATION",
    "FIELD",
    "ROW_POLICY",
    "PURPOSE",
]
FilterProofState = Literal["SUPPORTED_PRE_TRAVERSAL", "UNSUPPORTED", "UNPROVEN", "NOT_READY"]
ResultStatus = Literal[
    "SUCCEEDED",
    "NO_MATCH",
    "DENIED",
    "NOT_READY",
    "FAILED",
    "UNSUPPORTED_RELATION_PATH",
    "POLICY_FILTER_UNSUPPORTED",
    "VISIBILITY_MISMATCH",
    "TENANT_MISMATCH",
    "INTEGRITY_MISMATCH",
    "EVIDENCE_GAP",
    "CURSOR_INVALID",
    "DEADLINE_EXCEEDED",
    "BUDGET_EXHAUSTED",
    "CANCELLED",
]


def _unique(values: tuple[str, ...], name: str) -> tuple[str, ...]:
    if len(values) != len(set(values)):
        raise ValueError(f"{name} must be unique")
    return values


class GraphStepRefV1(StrictContract):
    step_id: Text
    necessity: Literal["REQUIRED", "OPTIONAL"]
    on_failure: Literal["FAIL_PLAN", "EMIT_PARTIAL_WARNING"]

    @model_validator(mode="after")
    def coherent_failure(self) -> Self:
        expected = "FAIL_PLAN" if self.necessity == "REQUIRED" else "EMIT_PARTIAL_WARNING"
        if self.on_failure != expected:
            raise ValueError("necessity and on_failure disagree")
        return self


class AuthorizedGraphContextV1(StrictContract):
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
        return _unique(values, str(getattr(info, "field_name", "values")))


class CurrentGraphBindingV1(StrictContract):
    mode: Literal["CURRENT"] = "CURRENT"
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256
    head_token: Text
    #: Informational only: L3-M03 binds CURRENT reads to ``manifest_checksum``.
    graph_projection_version: int | None = Field(default=None, ge=1)
    attestation: VersionedRefV1


class PinnedGraphBindingV1(StrictContract):
    mode: Literal["PINNED_MANIFEST"] = "PINNED_MANIFEST"
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    historical_access_reason: Text
    history_permission: VersionedRefV1


GraphBindingV1 = Annotated[
    CurrentGraphBindingV1 | PinnedGraphBindingV1, Field(discriminator="mode")
]


class GraphAnchorV1(StrictContract):
    entity_type: EntityType
    stable_id: Text


class NeighborsDirectiveV1(StrictContract):
    query_family: Literal["NEIGHBORS"] = "NEIGHBORS"
    anchor: GraphAnchorV1
    entity_types: tuple[EntityType, ...] = Field(min_length=1, max_length=4)
    relation_types: tuple[RelationType, ...] = Field(min_length=1, max_length=6)
    direction: Direction

    @field_validator("entity_types", "relation_types")
    @classmethod
    def unique_allowlists(cls, values: tuple[str, ...], info: object) -> tuple[str, ...]:
        return _unique(values, str(getattr(info, "field_name", "allowlist")))


class PathDirectiveV1(StrictContract):
    query_family: Literal["PATH"] = "PATH"
    anchor: GraphAnchorV1
    target: GraphAnchorV1
    entity_types: tuple[EntityType, ...] = Field(min_length=1, max_length=4)
    relation_types: tuple[RelationType, ...] = Field(min_length=1, max_length=6)
    direction: Direction

    @field_validator("entity_types", "relation_types")
    @classmethod
    def unique_allowlists(cls, values: tuple[str, ...], info: object) -> tuple[str, ...]:
        return _unique(values, str(getattr(info, "field_name", "allowlist")))


GraphQueryDirectiveV1 = Annotated[
    NeighborsDirectiveV1 | PathDirectiveV1, Field(discriminator="query_family")
]


class FilterProofV1(StrictContract):
    dimension: FilterDimension
    state: FilterProofState
    producer_contract_checksum: Sha256
    safe_detail_code: Text | None = None


class GraphCapabilityV1(StrictContract):
    producer: VersionedRefV1
    state: Literal["AVAILABLE", "DEGRADED", "NOT_READY", "UNSUPPORTED"]
    binding_proof: Literal["REQUEST_SCOPED_PRODUCER_GUARANTEE", "UNPROVEN", "NOT_READY"]
    edge_evidence: Literal["PUBLIC_POINTERS", "MISSING", "NOT_READY"]
    cursor_profile: Literal["DISABLED", "SIGNED_FULL_CONTEXT"]


class GraphExecutionBudgetV1(StrictContract):
    max_depth: int = Field(ge=1, le=3)
    limit: int = Field(ge=1, le=100)
    timeout_ms: int = Field(ge=10, le=5000)
    remaining_deadline_ms: int = Field(ge=1)
    max_transient_retries: int = Field(ge=0, le=2)
    cursor: str | None = Field(default=None, max_length=4096)


class GraphExecutionRequestV1(StrictContract):
    contract: Literal["data-platform.l4.m05.graph-execution.v1"]
    schema_version: Literal["1.0"]
    request_id: Text
    correlation_id: Text
    organization_id: OrganizationId
    plan_id: Text
    step: GraphStepRefV1
    authorization: AuthorizedGraphContextV1
    binding: GraphBindingV1
    directive: GraphQueryDirectiveV1
    filter_proofs: tuple[FilterProofV1, ...] = Field(min_length=1, max_length=16)
    capability: GraphCapabilityV1
    budget: GraphExecutionBudgetV1

    @model_validator(mode="after")
    def coherent_context(self) -> Self:
        if self.organization_id != self.authorization.organization_id:
            raise ValueError("request and authorization organizations differ")
        if self.organization_id != self.binding.organization_id:
            raise ValueError("request and binding organizations differ")
        if self.binding.scope_key not in self.authorization.permitted_scope_keys:
            raise ValueError("binding scope is not authorized")
        dimensions = [item.dimension for item in self.filter_proofs]
        if len(dimensions) != len(set(dimensions)):
            raise ValueError("filter proof dimensions must be unique")
        if (
            self.budget.cursor is not None
            and self.capability.cursor_profile != "SIGNED_FULL_CONTEXT"
        ):
            raise ValueError("cursor requires a signed full-context capability")
        return self


class GraphNodeCandidateV1(StrictContract):
    stable_id: Text
    entity_type: EntityType
    snapshot_checksum: Sha256
    artifact_id: Text
    artifact_version: int | None = Field(default=None, ge=1)
    artifact_checksum: Sha256
    membership_state: MembershipState
    evidence_reference_ids: tuple[Text, ...]

    @field_validator("evidence_reference_ids")
    @classmethod
    def unique_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique(values, "evidence_reference_ids")


class GraphEdgeCandidateV1(StrictContract):
    relation_id: Text
    relation_type: RelationType
    relation_version: int = Field(ge=1)
    relation_checksum: Sha256
    source_stable_id: Text
    source_type: EntityType
    target_stable_id: Text
    target_type: EntityType
    membership_state: MembershipState
    traversal_orientation: TraversalOrientation
    evidence_reference_ids: tuple[Text, ...]

    @field_validator("evidence_reference_ids")
    @classmethod
    def unique_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique(values, "evidence_reference_ids")


class GraphEvidenceCandidateV1(StrictContract):
    candidate_id: Sha256
    nodes: tuple[GraphNodeCandidateV1, ...] = Field(min_length=2, max_length=4)
    edges: tuple[GraphEdgeCandidateV1, ...] = Field(min_length=1, max_length=3)
    evidence_completeness: EvidenceCompleteness

    @model_validator(mode="after")
    def coherent_topology(self) -> Self:
        if len(self.nodes) != len(self.edges) + 1:
            raise ValueError("path must contain exactly one more node than edge")
        if len({item.stable_id for item in self.nodes}) != len(self.nodes):
            raise ValueError("candidate path cannot contain a cycle")
        return self


class GraphBranchOutcomeV1(StrictContract):
    producer_status: Literal["READY", "NOT_READY", "DENIED", "UNAVAILABLE", "NOT_CALLED"]
    attempt_count: int = Field(ge=0, le=3)
    graph_call_count: int = Field(ge=0, le=3)
    safe_code: str | None = Field(default=None, pattern=r"^L4-M05-[A-Z0-9-]+$")

    @model_validator(mode="after")
    def coherent_counts(self) -> Self:
        if self.producer_status == "NOT_CALLED" and (self.attempt_count or self.graph_call_count):
            raise ValueError("not-called outcome requires zero counters")
        if self.graph_call_count > self.attempt_count:
            raise ValueError("graph calls cannot exceed attempts")
        return self


class GraphRetrievalResultV1(StrictContract):
    contract: Literal["data-platform.l4.m05.graph-result.v1"]
    schema_version: Literal["1.0"]
    request_id: Text
    correlation_id: Text
    organization_id: OrganizationId
    plan_id: Text
    step_id: Text
    status: ResultStatus
    query_family: Literal["NEIGHBORS", "PATH"]
    policy_checksum: Sha256
    binding_ref: Text
    candidates: tuple[GraphEvidenceCandidateV1, ...] = Field(max_length=100)
    outcome: GraphBranchOutcomeV1
    graph_call_count: int = Field(ge=0, le=3)
    next_cursor: str | None = Field(default=None, max_length=4096)
    warning_codes: tuple[str, ...] = Field(max_length=16)
    error: SafeErrorV1 | None

    @field_validator("warning_codes")
    @classmethod
    def valid_warnings(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        _unique(values, "warning_codes")
        if any(not value.startswith("L4-M05-") for value in values):
            raise ValueError("warning code is not owned by L4-M05")
        return values

    @model_validator(mode="after")
    def coherent_result(self) -> Self:
        if self.graph_call_count != self.outcome.graph_call_count:
            raise ValueError("graph call count differs from outcome")
        if self.status == "SUCCEEDED":
            if not self.candidates or self.error is not None:
                raise ValueError("success requires candidates and no error")
        elif self.status == "NO_MATCH":
            if self.candidates or self.error is not None:
                raise ValueError("no-match requires no candidates and no error")
        elif self.candidates or self.error is None:
            raise ValueError("non-success requires no candidates and one safe error")
        identities = [item.candidate_id for item in self.candidates]
        if len(identities) != len(set(identities)):
            raise ValueError("candidate identities must be unique")
        return self


__all__ = [name for name in globals() if name.endswith("V1") and not name.startswith("_")]
