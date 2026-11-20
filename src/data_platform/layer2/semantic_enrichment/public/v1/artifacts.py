"""Typed immutable semantic artifact contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from .common import (
    ExactRefV1,
    ProtectedPayloadRefV1,
    SemanticArtifactKind,
    SemanticPolicyBindingV1,
    SemanticSubjectRefV1,
    SemanticValueState,
    Sha256,
    StrictContract,
)


class TruthValue(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


class ConditionOperator(StrEnum):
    ATOM = "ATOM"
    AND = "AND"
    OR = "OR"
    NOT = "NOT"


class ClaimPolarity(StrEnum):
    POSITIVE = "POSITIVE"
    NEGATIVE = "NEGATIVE"
    UNKNOWN = "UNKNOWN"


class ClaimModality(StrEnum):
    FACT = "FACT"
    ALLEGATION = "ALLEGATION"
    INFERENCE = "INFERENCE"
    REQUIREMENT = "REQUIREMENT"
    PERMISSION = "PERMISSION"
    PROHIBITION = "PROHIBITION"
    UNKNOWN = "UNKNOWN"


class SemanticRelationType(StrEnum):
    PLACED = "PLACED"
    RAISED_BY = "RAISED_BY"
    CONCERNS_ORDER = "CONCERNS_ORDER"
    MENTIONS = "MENTIONS"
    MENTIONS_POLICY = "MENTIONS_POLICY"
    ASSESSED_UNDER = "ASSESSED_UNDER"


class ConditionNodeV1(StrictContract):
    operator: ConditionOperator
    truth_value: TruthValue
    expression_code: str | None = Field(default=None, min_length=1, max_length=128)
    children: tuple[ConditionNodeV1, ...] = Field(default=(), max_length=50)

    @model_validator(mode="after")
    def valid_shape_and_depth(self) -> Self:
        if self.operator == ConditionOperator.ATOM:
            if self.expression_code is None or self.children:
                raise ValueError("ATOM requires expression_code and no children")
        elif self.operator == ConditionOperator.NOT:
            if len(self.children) != 1 or self.expression_code is not None:
                raise ValueError("NOT requires exactly one child")
        elif len(self.children) < 2 or self.expression_code is not None:
            raise ValueError("AND/OR require at least two children")

        def depth(node: ConditionNodeV1) -> int:
            return 1 + max((depth(child) for child in node.children), default=0)

        def count(node: ConditionNodeV1) -> int:
            return 1 + sum(count(child) for child in node.children)

        if depth(self) > 5 or count(self) > 50:
            raise ValueError("condition tree exceeds depth or node limit")
        return self


class ConfidenceBreakdownV1(StrictContract):
    formula: Literal["SEMCONF-1"] = "SEMCONF-1"
    processor_bp: int = Field(ge=0, le=10000)
    evidence_bp: int = Field(ge=0, le=10000)
    source_bp: int = Field(ge=0, le=10000)
    consistency_bp: int = Field(ge=0, le=10000)
    raw_score_bp: int = Field(ge=0, le=10000)
    decision_score_bp: int = Field(ge=0, le=10000)
    calibration_state: Literal["CALIBRATED", "UNCALIBRATED", "REVIEW_ONLY"]

    @model_validator(mode="after")
    def formula_and_cap(self) -> Self:
        expected = (
            40 * self.processor_bp
            + 30 * self.evidence_bp
            + 15 * self.source_bp
            + 15 * self.consistency_bp
        ) // 100
        if self.raw_score_bp != expected:
            raise ValueError("raw score does not match SEMCONF-1")
        if self.calibration_state != "CALIBRATED" and self.decision_score_bp > 8999:
            raise ValueError("uncalibrated/review-only score is capped at 8999")
        if self.decision_score_bp > self.raw_score_bp:
            raise ValueError("decision score cannot exceed raw score")
        return self


class ReviewDispositionV1(StrictContract):
    state: Literal["ACCEPTED", "REVIEW_REQUIRED", "REJECTED", "SUPERSEDED"]
    reason_codes: tuple[str, ...] = ()
    machine_score_bp: int = Field(ge=0, le=10000)
    applied_review_receipt: ExactRefV1 | None = None

    @model_validator(mode="after")
    def reasons_are_unique(self) -> Self:
        if len(set(self.reason_codes)) != len(self.reason_codes):
            raise ValueError("disposition reason codes must be unique")
        return self


class EvidenceBindingV1(StrictContract):
    evidence: ExactRefV1
    support_role: Literal["PRIMARY", "CORROBORATING", "CONTRADICTING", "CONTEXT"]


class ProcessorBasisV1(StrictContract):
    processor_kind: Literal["RULE", "MODEL"]
    processor_id: str = Field(min_length=1, max_length=128)
    processor_version: str = Field(min_length=1, max_length=64)
    processor_checksum: Sha256


class SemanticArtifactBaseV1(StrictContract):
    contract: Literal["data-platform.l2.m06.semantic-artifact.v1"] = (
        "data-platform.l2.m06.semantic-artifact.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    artifact_id: str = Field(min_length=1, max_length=128)
    logical_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    predecessor: ExactRefV1 | None = None
    artifact_kind: SemanticArtifactKind
    subject: SemanticSubjectRefV1
    semantic_key: str = Field(min_length=1, max_length=256)
    payload: ProtectedPayloadRefV1 | None = None
    processors: tuple[ProcessorBasisV1, ...] = Field(default=(), max_length=32)
    evidence: tuple[EvidenceBindingV1, ...] = Field(min_length=1, max_length=32)
    evidence_root: Sha256
    support_coverage_bp: int = Field(ge=0, le=10000)
    confidence: ConfidenceBreakdownV1
    disposition: ReviewDispositionV1
    binding: SemanticPolicyBindingV1
    artifact_checksum: Sha256
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def exact_lineage_and_acceptance(self) -> Self:
        if self.subject.reference.organization_id != self.organization_id:
            raise ValueError("semantic subject organization mismatch")
        if any(item.evidence.organization_id != self.organization_id for item in self.evidence):
            raise ValueError("semantic evidence organization mismatch")
        if self.version == 1 and self.predecessor is not None:
            raise ValueError("first artifact version cannot have a predecessor")
        if self.version > 1 and self.predecessor is None:
            raise ValueError("successor artifact requires a predecessor")
        if self.disposition.state == "ACCEPTED":
            if self.support_coverage_bp != 10000:
                raise ValueError("accepted artifact requires full support coverage")
            if (
                self.confidence.decision_score_bp < 9000
                and self.disposition.applied_review_receipt is None
            ):
                raise ValueError("machine acceptance requires score >= 9000")
        return self


class SemanticMetadataV1(SemanticArtifactBaseV1):
    artifact_kind: Literal[SemanticArtifactKind.SEMANTIC_METADATA] = (
        SemanticArtifactKind.SEMANTIC_METADATA
    )
    metadata_type: str = Field(min_length=1, max_length=128)


class EnrichmentValueV1(SemanticArtifactBaseV1):
    artifact_kind: Literal[SemanticArtifactKind.ENRICHMENT_VALUE] = (
        SemanticArtifactKind.ENRICHMENT_VALUE
    )
    value_state: SemanticValueState
    datatype: str = Field(min_length=1, max_length=64)
    derivation_formula: str | None = Field(default=None, min_length=1, max_length=512)

    @model_validator(mode="after")
    def only_valid_has_payload(self) -> Self:
        if (self.value_state == SemanticValueState.VALID) != (self.payload is not None):
            raise ValueError("only VALID enrichment values carry a payload")
        return self


class EntityMentionV1(SemanticArtifactBaseV1):
    artifact_kind: Literal[SemanticArtifactKind.ENTITY_MENTION] = (
        SemanticArtifactKind.ENTITY_MENTION
    )
    mention_type: str = Field(min_length=1, max_length=128)
    surface_form_checksum: Sha256
    link_state: Literal["UNLINKED", "CANDIDATE", "LINKED", "REJECTED"]
    linked_entity: ExactRefV1 | None = None

    @model_validator(mode="after")
    def exact_link(self) -> Self:
        if (self.link_state == "LINKED") != (self.linked_entity is not None):
            raise ValueError("LINKED mention requires one exact M05 entity reference")
        if self.linked_entity is not None and self.linked_entity.owner != "L2-M05":
            raise ValueError("linked mention target must be owned by M05")
        return self


class SemanticClaimV1(SemanticArtifactBaseV1):
    artifact_kind: Literal[SemanticArtifactKind.SEMANTIC_CLAIM] = (
        SemanticArtifactKind.SEMANTIC_CLAIM
    )
    predicate: str = Field(min_length=1, max_length=128)
    polarity: ClaimPolarity
    modality: ClaimModality
    condition: ConditionNodeV1 | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None


class RelationshipClaimV1(SemanticArtifactBaseV1):
    artifact_kind: Literal[SemanticArtifactKind.RELATIONSHIP_CLAIM] = (
        SemanticArtifactKind.RELATIONSHIP_CLAIM
    )
    relation_type: SemanticRelationType
    object_subject: SemanticSubjectRefV1
    upstream_relation: ExactRefV1 | None = None

    @model_validator(mode="after")
    def projection_is_exact(self) -> Self:
        if self.object_subject.reference.organization_id != self.organization_id:
            raise ValueError("relationship object organization mismatch")
        if self.upstream_relation is not None and self.upstream_relation.owner != "L2-M05":
            raise ValueError("upstream relationship projection must reference M05")
        return self


class DerivedAssessmentV1(SemanticArtifactBaseV1):
    artifact_kind: Literal[SemanticArtifactKind.DERIVED_ASSESSMENT] = (
        SemanticArtifactKind.DERIVED_ASSESSMENT
    )
    fact_refs: tuple[ExactRefV1, ...] = Field(min_length=1, max_length=100)
    policy_refs: tuple[ExactRefV1, ...] = Field(min_length=1, max_length=32)
    conclusion_code: str = Field(min_length=1, max_length=128)
    advisory: Literal[True] = True


SemanticArtifactV1 = Annotated[
    SemanticMetadataV1
    | EnrichmentValueV1
    | EntityMentionV1
    | SemanticClaimV1
    | RelationshipClaimV1
    | DerivedAssessmentV1,
    Field(discriminator="artifact_kind"),
]


class ConflictRecordV1(StrictContract):
    contract: Literal["data-platform.l2.m06.conflict-record.v1"] = (
        "data-platform.l2.m06.conflict-record.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    conflict_id: str = Field(min_length=1, max_length=128)
    logical_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    predecessor: ExactRefV1 | None = None
    semantic_key: str = Field(min_length=1, max_length=256)
    compared: tuple[ExactRefV1, ...] = Field(min_length=2, max_length=100)
    reason_code: str = Field(min_length=1, max_length=64)
    state: Literal["OPEN", "RESOLVED_BY_POLICY", "RESOLVED_BY_REVIEW", "DEFERRED"]
    resolution: ExactRefV1 | None = None
    policy_root: Sha256
    conflict_checksum: Sha256

    @model_validator(mode="after")
    def valid_resolution(self) -> Self:
        if any(ref.organization_id != self.organization_id for ref in self.compared):
            raise ValueError("conflict references must share an organization")
        if self.state == "OPEN" and self.resolution is not None:
            raise ValueError("open conflict cannot have a resolution")
        if self.state.startswith("RESOLVED") and self.resolution is None:
            raise ValueError("resolved conflict requires an exact resolution")
        return self


__all__ = [
    "ClaimModality",
    "ClaimPolarity",
    "ConditionNodeV1",
    "ConditionOperator",
    "ConfidenceBreakdownV1",
    "ConflictRecordV1",
    "DerivedAssessmentV1",
    "EnrichmentValueV1",
    "EntityMentionV1",
    "EvidenceBindingV1",
    "ProcessorBasisV1",
    "RelationshipClaimV1",
    "ReviewDispositionV1",
    "SemanticArtifactV1",
    "SemanticClaimV1",
    "SemanticMetadataV1",
    "SemanticRelationType",
    "TruthValue",
]
