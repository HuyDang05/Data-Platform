"""Strict common values for the L2-M05 public boundary."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import StrictContract

BasisPoints = Annotated[int, Field(ge=0, le=10_000)]
SafeCode = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")]
CanonicalizationVersion = Literal["L2-M05-CANONICAL-JSON-V1"]


class EntityType(StrEnum):
    CUSTOMER = "CUSTOMER"
    ORDER = "ORDER"
    TICKET_COMPLAINT = "TICKET_COMPLAINT"
    DOCUMENT_MENTION = "DOCUMENT_MENTION"


class CandidateKind(StrEnum):
    SAME_ENTITY = "SAME_ENTITY"
    TYPED_RELATION = "TYPED_RELATION"


class DecisionZone(StrEnum):
    AUTO_LINK = "AUTO_LINK"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    NO_LINK = "NO_LINK"


class ConflictSeverity(StrEnum):
    NONE = "NONE"
    REVIEWABLE = "REVIEWABLE"
    FATAL = "FATAL"


class RelationType(StrEnum):
    PLACED = "PLACED"
    RAISED_BY = "RAISED_BY"
    CONCERNS_ORDER = "CONCERNS_ORDER"
    MENTIONS = "MENTIONS"
    COREFERS_WITH = "COREFERS_WITH"
    MENTIONS_POLICY = "MENTIONS_POLICY"


class EntityResolutionInputBindingV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    normalization_batch_id: str = Field(min_length=1, max_length=512)
    normalization_root: str = Field(pattern=r"^[a-f0-9]{64}$")
    normalization_policy_root: str = Field(pattern=r"^[a-f0-9]{64}$")
    terminal_checkpoint_id: str = Field(min_length=1, max_length=512)
    input_binding_digest: str = Field(pattern=r"^[a-f0-9]{64}$")


__all__ = [
    "BasisPoints",
    "CandidateKind",
    "CanonicalizationVersion",
    "ConflictSeverity",
    "DecisionZone",
    "EntityResolutionInputBindingV1",
    "EntityType",
    "RelationType",
    "SafeCode",
]
