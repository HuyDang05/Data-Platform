"""DRAFT V1 execution, hit, and result contracts for L4-M03."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, JsonValue, model_validator

from .common import (
    ClassificationV1,
    OrganizationId,
    ReferenceId,
    SafeErrorV1,
    Sha256,
    StrictContract,
    Text,
    VersionedRefV1,
)

FilterDimension = Literal[
    "ORGANIZATION", "SCOPE", "ASSET", "SOURCE", "ROW", "FIELD", "CLASSIFICATION"
]
QueryKind = Literal[
    "GET_ENTITY",
    "LIST_RECORDS",
    "LIST_FACTS",
    "LIST_DOCUMENT_ELEMENTS",
    "LIST_MEMBERS",
    "LIST_RELATIONS",
    "LIST_ENTITY_RECORDS",
]


class StepRefV1(StrictContract):
    step_id: Text
    necessity: Literal["REQUIRED", "OPTIONAL"]
    on_failure: Literal["FAIL_PLAN", "EMIT_PARTIAL_WARNING"]
    binding_ref: Text
    timeout_ms: int = Field(ge=1)

    @model_validator(mode="after")
    def coherent_failure(self) -> Self:
        expected = "FAIL_PLAN" if self.necessity == "REQUIRED" else "EMIT_PARTIAL_WARNING"
        if self.on_failure != expected:
            raise ValueError("necessity and on_failure disagree")
        return self


class AuthorizationContextV1(StrictContract):
    principal_id: Text
    organization_id: OrganizationId
    purpose_code: Text
    policy: VersionedRefV1
    permitted_scope_keys: tuple[Text, ...] = Field(min_length=1, max_length=4)
    mandatory_filter_dimensions: tuple[FilterDimension, ...] = ()
    obligation_codes: tuple[Text, ...] = Field(default=(), max_length=32)


class FullSnapshotBindingV1(StrictContract):
    binding_ref: Text
    organization_id: OrganizationId
    scope_key: Text
    selector_mode: Literal["CURRENT", "PINNED_MANIFEST"]
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256
    projection_version: int = Field(ge=1)
    eligibility: Literal["SERVING_ELIGIBLE"] = "SERVING_ELIGIBLE"
    historical_access_reason: Text | None = None


class GetEntityDirectiveV1(StrictContract):
    query_kind: Literal["GET_ENTITY"] = "GET_ENTITY"
    entity_id: Text
    include_members: bool = False
    include_relations: bool = False


class ListRecordsDirectiveV1(StrictContract):
    query_kind: Literal["LIST_RECORDS"] = "LIST_RECORDS"
    collection: Text
    business_key: Text | None = None
    source_record_reference: ReferenceId | None = None
    source_asset_id: Text | None = None

    @model_validator(mode="after")
    def requires_narrowing_key(self) -> Self:
        if not any((self.business_key, self.source_record_reference, self.source_asset_id)):
            raise ValueError("LIST_RECORDS requires a supported narrowing key")
        return self


class ListFactsDirectiveV1(StrictContract):
    query_kind: Literal["LIST_FACTS"] = "LIST_FACTS"
    fact_key: Text | None = None
    subject_id: Text | None = None

    @model_validator(mode="after")
    def requires_narrowing_key(self) -> Self:
        if self.fact_key is None and self.subject_id is None:
            raise ValueError("LIST_FACTS requires fact_key or subject_id")
        return self


class ListDocumentElementsDirectiveV1(StrictContract):
    query_kind: Literal["LIST_DOCUMENT_ELEMENTS"] = "LIST_DOCUMENT_ELEMENTS"
    document_id: Text
    source_asset_id: Text | None = None
    from_reading_order: int | None = Field(default=None, ge=1)


class ListMembersDirectiveV1(StrictContract):
    query_kind: Literal["LIST_MEMBERS"] = "LIST_MEMBERS"
    entity_id: Text


class ListRelationsDirectiveV1(StrictContract):
    query_kind: Literal["LIST_RELATIONS"] = "LIST_RELATIONS"
    entity_id: Text
    predicate: Text | None = None
    direction: Literal["OUTBOUND", "INBOUND", "BOTH"]


class ListEntityRecordsDirectiveV1(StrictContract):
    query_kind: Literal["LIST_ENTITY_RECORDS"] = "LIST_ENTITY_RECORDS"
    entity_id: Text


StructuredQueryDirectiveV1 = Annotated[
    GetEntityDirectiveV1
    | ListRecordsDirectiveV1
    | ListFactsDirectiveV1
    | ListDocumentElementsDirectiveV1
    | ListMembersDirectiveV1
    | ListRelationsDirectiveV1
    | ListEntityRecordsDirectiveV1,
    Field(discriminator="query_kind"),
]


class FilterProofV1(StrictContract):
    dimension: FilterDimension
    status: Literal["SUPPORTED", "UNSUPPORTED", "UNPROVEN", "NOT_READY"]
    enforcement_stage: Literal["PRE_LIMIT_PAGE", "NONE"]

    @model_validator(mode="after")
    def coherent_stage(self) -> Self:
        if (self.status == "SUPPORTED") != (self.enforcement_stage == "PRE_LIMIT_PAGE"):
            raise ValueError("only supported filters use PRE_LIMIT_PAGE")
        return self


class CuratedCapabilityProofV1(StrictContract):
    producer: VersionedRefV1
    state: Literal["AVAILABLE", "NOT_READY", "UNSUPPORTED"]
    query_families: tuple[QueryKind, ...]
    selector_modes: tuple[Literal["CURRENT", "PINNED_MANIFEST"], ...]
    filter_proofs: tuple[FilterProofV1, ...] = ()
    cursor_enabled: Literal[False] = False
    max_limit: int = Field(ge=1, le=100)


class ExecutionBudgetV1(StrictContract):
    remaining_deadline_ms: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    max_calls: Literal[1] = 1
    max_pages: Literal[1] = 1


class StructuredExecutionRequestV1(StrictContract):
    contract: Literal["data-platform.l4.m03.structured-execution.v1"] = (
        "data-platform.l4.m03.structured-execution.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    plan_id: Text
    step: StepRefV1
    policy: VersionedRefV1
    authorization: AuthorizationContextV1
    binding: FullSnapshotBindingV1
    structured_query: StructuredQueryDirectiveV1
    capability: CuratedCapabilityProofV1
    budget: ExecutionBudgetV1

    @model_validator(mode="after")
    def coherent_context(self) -> Self:
        if self.policy != self.authorization.policy:
            raise ValueError("policy references differ")
        if self.authorization.organization_id != self.binding.organization_id:
            raise ValueError("organization differs")
        if self.binding.scope_key not in self.authorization.permitted_scope_keys:
            raise ValueError("scope is not authorized")
        if self.step.binding_ref != self.binding.binding_ref:
            raise ValueError("step binding differs")
        if self.structured_query.query_kind not in self.capability.query_families:
            raise ValueError("query family is unsupported")
        if self.binding.selector_mode not in self.capability.selector_modes:
            raise ValueError("selector mode is unsupported")
        return self


class NormalizedValueV1(StrictContract):
    kind: Literal[
        "TEXT",
        "BOOLEAN",
        "INTEGER",
        "DECIMAL",
        "DATE",
        "LOCAL_TIME",
        "LOCAL_DATETIME",
        "OFFSET_DATETIME",
        "INSTANT",
        "DURATION",
        "EMAIL",
        "PHONE",
        "CUSTOMER_CODE",
        "MONEY",
        "QUANTITY",
        "ENUM",
        "ARRAY",
        "OBJECT",
    ]
    value: str | bool | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    unit: str | None = Field(default=None, min_length=1, max_length=64)
    items: tuple[NormalizedValueV1, ...] | None = Field(default=None, max_length=500)
    entries: dict[str, NormalizedValueV1] | None = None

    @model_validator(mode="after")
    def valid_shape(self) -> Self:
        if self.kind == "ARRAY" and self.items is None:
            raise ValueError("ARRAY requires items")
        if self.kind == "OBJECT" and self.entries is None:
            raise ValueError("OBJECT requires entries")
        if self.kind == "MONEY" and (self.value is None or self.currency is None):
            raise ValueError("MONEY requires value and currency")
        if self.kind == "QUANTITY" and (self.value is None or self.unit is None):
            raise ValueError("QUANTITY requires value and unit")
        if self.kind not in {"ARRAY", "OBJECT"} and self.value is None:
            raise ValueError(f"{self.kind} requires value")
        if self.entries is not None and len(self.entries) > 500:
            raise ValueError("entries exceeds 500")
        return self


class FieldBaseV1(StrictContract):
    classification: ClassificationV1
    evidence_reference_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    field_checksum: Sha256


class ValidFieldV1(FieldBaseV1):
    state: Literal["VALID"] = "VALID"
    value: NormalizedValueV1


class EmptyFieldV1(FieldBaseV1):
    state: Literal["EMPTY"] = "EMPTY"
    empty_subtype: Literal["ZERO_LENGTH", "WHITESPACE_ONLY", "EMPTY_COLLECTION", "EMPTY_OBJECT"]


class NonValueFieldV1(FieldBaseV1):
    state: Literal["MISSING", "EXPLICIT_NULL", "UNKNOWN", "INVALID", "REDACTED"]


FieldStateV1 = Annotated[
    ValidFieldV1 | EmptyFieldV1 | NonValueFieldV1, Field(discriminator="state")
]


class PayloadBaseV1(StrictContract):
    item_type: str


class CuratedRecordPayloadV1(PayloadBaseV1):
    item_type: Literal["CURATED_RECORD"] = "CURATED_RECORD"
    collection: Text
    business_key: Text | None = None
    source_record_reference: ReferenceId
    event_at: str | None = None
    fields: dict[str, FieldStateV1] = Field(default_factory=dict)


class DocumentElementPayloadV1(PayloadBaseV1):
    item_type: Literal["DOCUMENT_ELEMENT"] = "DOCUMENT_ELEMENT"
    document_id: Text
    element_id: Text
    parent_element_id: Text | None = None
    reading_order: int = Field(ge=1)
    role: Text
    heading_path: tuple[Text, ...] = ()
    page_number: int | None = Field(default=None, ge=1)
    text: str = Field(default="", max_length=200_000)
    text_checksum: Sha256
    citation_locator: dict[str, JsonValue]


class CanonicalEntityPayloadV1(PayloadBaseV1):
    item_type: Literal["CANONICAL_ENTITY"] = "CANONICAL_ENTITY"
    entity_id: Text
    entity_type: Literal["CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT", "DOCUMENT_MENTION"]
    entity_version: int = Field(ge=1)
    snapshot_id: Sha256 | None = None
    snapshot_checksum: Sha256 | None = None
    predecessor_snapshot_id: Sha256 | None = None
    attributes: dict[str, FieldStateV1] = Field(default_factory=dict)


class EntityMemberPayloadV1(PayloadBaseV1):
    item_type: Literal["ENTITY_MEMBER"] = "ENTITY_MEMBER"
    entity_id: Text
    member_id: Text
    member_version_id: Text
    normalized_output_reference: ReferenceId | None = None
    decision_id: Text | None = None
    membership_state: Literal["ACTIVE", "SUPERSEDED"]
    confidence_bp: int | None = Field(default=None, ge=0, le=10_000)


class EntityRelationPayloadV1(PayloadBaseV1):
    item_type: Literal["ENTITY_RELATION"] = "ENTITY_RELATION"
    relation_id: Text
    subject_id: Text
    predicate: Text
    object_id: Text
    requested_direction: Literal["OUTBOUND", "INBOUND", "BOTH"] | None = None
    confidence_bp: int | None = Field(default=None, ge=0, le=10_000)


class SemanticFactPayloadV1(PayloadBaseV1):
    item_type: Literal["SEMANTIC_FACT"] = "SEMANTIC_FACT"
    fact_id: Text
    fact_key: Text
    value: JsonValue | None = None
    subject_ids: tuple[Text, ...] = Field(min_length=1)
    processors: tuple[Literal["RULE", "MODEL"], ...] = ()
    confidence_bp: int | None = Field(default=None, ge=0, le=10_000)
    disposition: Literal["ACCEPTED"] = "ACCEPTED"
    acceptance_basis: Literal["MACHINE", "HUMAN_REVIEWED"]
    review_receipt_reference: ReferenceId | None = None


StructuredPayloadV1 = Annotated[
    CuratedRecordPayloadV1
    | DocumentElementPayloadV1
    | CanonicalEntityPayloadV1
    | EntityMemberPayloadV1
    | EntityRelationPayloadV1
    | SemanticFactPayloadV1,
    Field(discriminator="item_type"),
]


class StructuredEvidenceHitV1(StrictContract):
    organization_id: OrganizationId
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    item_kind: Literal[
        "CURATED_RECORD",
        "DOCUMENT_ELEMENT",
        "CANONICAL_ENTITY",
        "ENTITY_MEMBER",
        "ENTITY_RELATION",
        "SEMANTIC_FACT",
    ]
    item_identity: Text
    item_version: int = Field(ge=1)
    item_checksum: Sha256
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    classification: ClassificationV1
    evidence_reference_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    source_reference_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    retrieval_state: Literal["VALIDATED"] = "VALIDATED"
    lineage_state: Literal["UNVERIFIED_REFERENCE"] = "UNVERIFIED_REFERENCE"
    payload: StructuredPayloadV1

    @model_validator(mode="after")
    def kind_matches_payload(self) -> Self:
        if self.item_kind != self.payload.item_type:
            raise ValueError("item_kind and payload differ")
        return self


ResultStatus = Literal[
    "SUCCEEDED",
    "NO_MATCH_IN_AUTHORIZED_SNAPSHOT",
    "ACCESS_DENIED",
    "POLICY_FILTER_UNSUPPORTED",
    "SNAPSHOT_MISMATCH",
    "CURSOR_INVALID",
    "DEPENDENCY_NOT_READY",
    "DEPENDENCY_FAILED",
    "INTEGRITY_MISMATCH",
    "BUDGET_EXHAUSTED",
    "DEADLINE_EXCEEDED",
]


class StructuredRetrievalResultV1(StrictContract):
    contract: Literal["data-platform.l4.m03.structured-result.v1"] = (
        "data-platform.l4.m03.structured-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    plan_id: Text
    step_id: Text
    binding_ref: Text
    status: ResultStatus
    hits: tuple[StructuredEvidenceHitV1, ...] = Field(default=(), max_length=100)
    warning_code: str | None = Field(default=None, pattern=r"^L4-M03-[A-Z0-9-]+$")
    error: SafeErrorV1 | None = None
    next_cursor: str | None = Field(default=None, min_length=1, max_length=4096)
    port_call_count: int = Field(ge=0, le=1)
    page_count: int = Field(ge=0, le=1)

    @model_validator(mode="after")
    def coherent_result(self) -> Self:
        if self.next_cursor is not None:
            raise ValueError("cursor is disabled in the initial profile")
        if self.status == "SUCCEEDED":
            if not self.hits or self.error is not None or self.port_call_count != 1:
                raise ValueError("successful result requires hits, one call, and no error")
        elif self.status == "NO_MATCH_IN_AUTHORIZED_SNAPSHOT":
            if self.hits or self.error is not None or self.port_call_count != 1:
                raise ValueError("no-match requires one completed call and no error")
        elif self.hits or self.error is None:
            raise ValueError("failure result requires no hits and one safe error")
        if self.page_count > self.port_call_count:
            raise ValueError("page count cannot exceed call count")
        return self


__all__ = [name for name in globals() if name.endswith("V1") and not name.startswith("_")]
