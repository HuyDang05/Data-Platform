"""Operator decisions on M05 review requirements.

A review requirement is the M05 statement "the evidence is not strong enough to
link these two members automatically".  An operator closes it with exactly one
decision: APPROVE (the link is true; M05 writes the relation) or REJECT (the
link is false; M05 records NO_LINK).  The decision is durable, immutable and is
honoured by later M05 runs over the same candidate.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import CandidateKind, RelationType


class EntityReviewAction(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class DecideEntityReviewRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["DECIDE_ENTITY_REVIEW"] = "DECIDE_ENTITY_REVIEW"
    organization_id: str = Field(min_length=1, max_length=64)
    review_requirement_id: Sha256
    action: EntityReviewAction
    actor_id: str = Field(min_length=1, max_length=128)
    note: str | None = Field(default=None, max_length=500)


class EntityReviewDecisionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_REVIEW_DECISION"] = "ENTITY_REVIEW_DECISION"
    organization_id: str = Field(min_length=1, max_length=64)
    review_decision_id: Sha256
    review_requirement_id: Sha256
    candidate_id: Sha256
    candidate_version: int = Field(ge=1)
    candidate_checksum: Sha256
    candidate_kind: CandidateKind
    relation_type: RelationType | None = None
    ordered_member_version_ids: tuple[Sha256, ...] = Field(min_length=2, max_length=2)
    action: EntityReviewAction
    actor_id: str = Field(min_length=1, max_length=128)
    note: str | None = Field(default=None, max_length=500)
    decided_at: datetime
    link_decision_id: Sha256
    relation_id: Sha256 | None = None
    record_checksum: Sha256

    @field_validator("decided_at")
    @classmethod
    def aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("decided_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def relation_only_for_approved_relations(self) -> Self:
        if self.relation_id is not None and (
            self.action != EntityReviewAction.APPROVE
            or self.candidate_kind != CandidateKind.TYPED_RELATION
        ):
            raise ValueError("only an approved typed relation produces a relation")
        if (self.candidate_kind == CandidateKind.TYPED_RELATION) != (
            self.relation_type is not None
        ):
            raise ValueError("typed relation decisions carry exactly their relation type")
        return self


__all__ = [
    "DecideEntityReviewRequestV1",
    "EntityReviewAction",
    "EntityReviewDecisionV1",
]
