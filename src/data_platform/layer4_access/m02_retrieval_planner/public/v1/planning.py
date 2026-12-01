"""DRAFT V1 input, plan, step, and decision contracts for L4-M02."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .common import (
    DecisionStatus,
    OrganizationId,
    QueryKind,
    QueryMode,
    Sha256,
    StrictContract,
    Text,
    VersionedRefV1,
)

EntityKind = Literal[
    "CUSTOMER",
    "ORDER",
    "TICKET_COMPLAINT",
    "DOCUMENT_MENTION",
    "MANIFEST",
    "ARTIFACT",
    "CHUNK",
    "CLAIM",
    "CATALOG_OBJECT",
    "SOURCE_REFERENCE",
]
Classification = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
FilterDimension = Literal[
    "SCOPE",
    "ASSET",
    "SOURCE",
    "DOCUMENT",
    "DOCUMENT_TYPE",
    "CLASSIFICATION",
    "FIELD",
    "ROW_POLICY",
    "ENTITY_TYPE",
    "RELATION_TYPE",
]


class ExactAnchorV1(StrictContract):
    anchor_kind: EntityKind
    stable_id: Text
    verification: Literal["INPUT_VERIFIED", "STEP_OUTPUT"]
    scope_key: Text
    producer_step_id: Text | None = None

    @model_validator(mode="after")
    def valid_producer(self) -> Self:
        if (self.verification == "STEP_OUTPUT") != (self.producer_step_id is not None):
            raise ValueError("STEP_OUTPUT requires exactly one producer_step_id")
        return self


class FilterSetV1(StrictContract):
    scope_keys: tuple[Text, ...] = Field(default=(), max_length=4)
    asset_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    source_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_types: tuple[Text, ...] = Field(default=(), max_length=32)
    classifications: tuple[Classification, ...] = Field(default=(), max_length=4)
    allowed_field_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    row_policy_ref: VersionedRefV1 | None = None

    @model_validator(mode="after")
    def unique_values(self) -> Self:
        for name in (
            "scope_keys",
            "asset_ids",
            "source_ids",
            "document_ids",
            "document_types",
            "classifications",
            "allowed_field_ids",
        ):
            values = getattr(self, name)
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")
        return self


class QuerySemanticsV1(StrictContract):
    query_kind: QueryKind
    requested_mode: QueryMode
    evidence_requirement: Literal["FACT_ONLY", "SOURCE_REQUIRED", "PATH_REQUIRED", "DISCOVERY_ONLY"]
    anchor: ExactAnchorV1 | None = None
    target_anchor: ExactAnchorV1 | None = None
    query_checksum: Sha256 | None = None
    entity_types: tuple[
        Literal["CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT_MENTION"], ...
    ] = ()
    relation_types: tuple[
        Literal[
            "PLACED",
            "RAISED_BY",
            "CONCERNS_ORDER",
            "MENTIONS",
            "COREFERS_WITH",
            "MENTIONS_POLICY",
        ],
        ...,
    ] = ()
    direction: Literal["OUTGOING", "INCOMING", "BOTH"] | None = None
    client_filters: FilterSetV1 = Field(default_factory=FilterSetV1)

    @model_validator(mode="after")
    def valid_shape(self) -> Self:
        if (
            self.query_kind
            in {
                QueryKind.EXACT_ENTITY,
                QueryKind.TYPED_RELATIONSHIP,
                QueryKind.PROVENANCE,
            }
            and self.anchor is None
        ):
            raise ValueError("query kind requires an exact anchor")
        if self.query_kind == QueryKind.RELEVANT_TEXT and self.query_checksum is None:
            raise ValueError("relevant text requires a safe query checksum")
        if self.query_kind == QueryKind.AMBIGUOUS_IDENTITY and self.anchor is not None:
            raise ValueError("ambiguous identity cannot carry an exact anchor")
        return self


class AuthorizedQueryContextV1(StrictContract):
    principal_id: Text
    organization_id: OrganizationId
    purpose_code: Text
    policy: VersionedRefV1
    permitted_scope_keys: tuple[Text, ...] = Field(min_length=1, max_length=4)
    filters: FilterSetV1
    obligation_codes: tuple[Text, ...] = Field(default=(), max_length=32)


class SnapshotBindingV1(StrictContract):
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    selector_mode: Literal["CURRENT", "PINNED_MANIFEST"]
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256
    eligibility: Literal["SERVING_ELIGIBLE"] = "SERVING_ELIGIBLE"
    head_token: str | None = Field(default=None, max_length=4096)
    store_projection_versions: dict[str, int] = Field(default_factory=dict, max_length=3)


class CapabilityProfileV1(StrictContract):
    scope_key: Text
    modality: Literal["CURATED", "LEXICAL", "DENSE", "GRAPH", "LINEAGE"]
    state: Literal["AVAILABLE", "DEGRADED", "NOT_READY", "UNSUPPORTED"]
    producer: VersionedRefV1
    supported_filter_dimensions: tuple[FilterDimension, ...] = ()
    selector_modes: tuple[Literal["CURRENT", "PINNED_MANIFEST"], ...] = Field(min_length=1)
    profile_root: Sha256 | None = None
    model_id: Text | None = None
    model_revision: Text | None = None
    vocabulary_root: Sha256 | None = None
    limits: dict[str, int] = Field(default_factory=dict, max_length=12)
    safe_detail_code: str | None = Field(default=None, max_length=128)


class PlanningBudgetV1(StrictContract):
    remaining_deadline_ms: int = Field(ge=1)
    max_scopes: int = Field(ge=1, le=4)
    max_steps: int = Field(ge=1, le=16)
    max_dependencies_per_step: int = Field(ge=0, le=4)
    max_concurrency: int = Field(ge=1, le=4)
    top_k: int = Field(ge=1, le=20)
    page_size: int = Field(ge=1, le=100)
    max_hops: int = Field(ge=1, le=3)
    max_nodes: int = Field(ge=1, le=100)
    lineage_limit: int = Field(ge=1, le=100)
    lineage_max_edges: int = Field(ge=1, le=12)
    predecessor_fan_out: int = Field(ge=1, le=20)


class PlanningRequestV1(StrictContract):
    contract: Literal["data-platform.l4.m02.planning-request.v1"] = (
        "data-platform.l4.m02.planning-request.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    organization_id: OrganizationId
    query: QuerySemanticsV1
    authorization: AuthorizedQueryContextV1
    snapshot_bindings: tuple[SnapshotBindingV1, ...] = Field(min_length=1, max_length=4)
    capabilities: tuple[CapabilityProfileV1, ...] = Field(min_length=1, max_length=20)
    budget: PlanningBudgetV1
    rule_set: VersionedRefV1

    @model_validator(mode="after")
    def coherent_context(self) -> Self:
        if self.organization_id != self.authorization.organization_id:
            raise ValueError("request and authorization organization differ")
        scopes = [binding.scope_key for binding in self.snapshot_bindings]
        if len(scopes) != len(set(scopes)):
            raise ValueError("snapshot scopes must be unique")
        if any(
            binding.organization_id != self.organization_id for binding in self.snapshot_bindings
        ):
            raise ValueError("snapshot organization differs")
        if not set(scopes).issubset(self.authorization.permitted_scope_keys):
            raise ValueError("snapshot scope is not authorized")
        pairs = [(item.scope_key, item.modality) for item in self.capabilities]
        if len(pairs) != len(set(pairs)):
            raise ValueError("capabilities must be unique by scope and modality")
        return self


class EffectiveFiltersV1(StrictContract):
    asset_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    source_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    document_types: tuple[Text, ...] = Field(default=(), max_length=32)
    classifications: tuple[Classification, ...] = Field(default=(), max_length=4)
    allowed_field_ids: tuple[Text, ...] = Field(default=(), max_length=100)
    row_policy_checksum: Sha256 | None = None


class StepLimitsV1(StrictContract):
    top_k: int | None = Field(default=None, ge=1, le=20)
    page_size: int | None = Field(default=None, ge=1, le=100)
    max_hops: int | None = Field(default=None, ge=1, le=3)
    max_nodes: int | None = Field(default=None, ge=1, le=100)
    lineage_limit: int | None = Field(default=None, ge=1, le=100)
    lineage_max_edges: int | None = Field(default=None, ge=1, le=12)
    fan_out: int | None = Field(default=None, ge=1, le=20)


class ProfileBindingV1(StrictContract):
    profile_root: Sha256
    model_id: Text | None = None
    model_revision: Text | None = None
    vocabulary_root: Sha256 | None = None


class RetrievalStepV1(StrictContract):
    step_id: Text
    ordinal: int = Field(ge=1, le=16)
    modality: Literal["STRUCTURED", "LEXICAL", "DENSE", "GRAPH", "LINEAGE"]
    necessity: Literal["REQUIRED", "OPTIONAL"]
    reason_code: Text
    binding_ref: Text
    depends_on: tuple[Text, ...] = Field(default=(), max_length=4)
    input_anchor_kind: EntityKind | Literal["STEP_OUTPUT"]
    input_anchor_id: Text
    effective_filters: EffectiveFiltersV1
    output_kind: Literal[
        "ENTITY_REF", "FACT_REF", "CHUNK_REF", "GRAPH_PATH_REF", "EVIDENCE_REF", "SOURCE_REF"
    ]
    limits: StepLimitsV1
    timeout_ms: int = Field(ge=1)
    on_failure: Literal["FAIL_PLAN", "EMIT_PARTIAL_WARNING"]
    profile_binding: ProfileBindingV1 | None = None

    @model_validator(mode="after")
    def valid_failure_and_profile(self) -> Self:
        if self.necessity == "REQUIRED" and self.on_failure != "FAIL_PLAN":
            raise ValueError("required steps must fail the plan")
        has_profile = self.profile_binding is not None
        if (self.modality in {"LEXICAL", "DENSE"}) != has_profile:
            raise ValueError("only lexical/dense steps require profile binding")
        return self


class PlanBindingV1(StrictContract):
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    selector_mode: Literal["CURRENT", "PINNED_MANIFEST"]
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256


class EffectiveBudgetV1(StrictContract):
    deadline_ms: int = Field(ge=1)
    max_steps: int = Field(ge=1, le=16)
    max_concurrency: int = Field(ge=1, le=4)


class RetrievalPlanV1(StrictContract):
    contract: Literal["data-platform.l4.m02.retrieval-plan.v1"] = (
        "data-platform.l4.m02.retrieval-plan.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    plan_id: Text
    fingerprint: Sha256
    rule_set: VersionedRefV1
    query_kind: Literal[
        "EXACT_ENTITY", "STRUCTURED_FILTER", "RELEVANT_TEXT", "TYPED_RELATIONSHIP", "PROVENANCE"
    ]
    selected_mode: Literal[
        "STRUCTURED", "LEXICAL", "DENSE", "HYBRID", "GRAPH", "LINEAGE", "COMPOUND"
    ]
    organization_id: OrganizationId
    policy: VersionedRefV1
    bindings: tuple[PlanBindingV1, ...] = Field(min_length=1, max_length=4)
    steps: tuple[RetrievalStepV1, ...] = Field(min_length=1, max_length=16)
    warning_obligations: tuple[str, ...] = Field(default=(), max_length=16)
    effective_budget: EffectiveBudgetV1

    @model_validator(mode="after")
    def valid_dag(self) -> Self:
        ids: set[str] = set()
        bindings = {item.binding_ref for item in self.bindings}
        for expected, step in enumerate(self.steps, start=1):
            if step.ordinal != expected or step.step_id in ids:
                raise ValueError("steps must have dense ordinals and unique ids")
            if step.binding_ref not in bindings or any(dep not in ids for dep in step.depends_on):
                raise ValueError("step binding/dependency is invalid or not topological")
            ids.add(step.step_id)
        return self


class PlanningDecisionV1(StrictContract):
    contract: Literal["data-platform.l4.m02.planning-decision.v1"] = (
        "data-platform.l4.m02.planning-decision.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    status: DecisionStatus
    reason_code: Annotated[str, Field(pattern=r"^L4-M02-[A-Z0-9-]+$", max_length=128)]
    owner_category: Literal[
        "L4_M01",
        "L4_M02",
        "L4_M08",
        "L3_M01",
        "L3_M02",
        "L3_M03",
        "L3_M04",
        "L4_RETRIEVER",
        "PLATFORM",
    ]
    retryability: Literal[
        "NOT_RETRYABLE", "RETRY_AFTER_CONTEXT_CHANGE", "RETRY_AFTER_DEPENDENCY_READY"
    ]
    safe_diagnostics: dict[str, str | int | bool | None] = Field(
        default_factory=dict, max_length=16
    )
    plan: RetrievalPlanV1 | None = None

    @model_validator(mode="after")
    def plan_exclusivity(self) -> Self:
        if (self.status == DecisionStatus.PLANNED) != (self.plan is not None):
            raise ValueError("only PLANNED decisions carry a plan")
        return self


__all__ = [name for name in globals() if name.endswith("V1") and not name.startswith("_")]
