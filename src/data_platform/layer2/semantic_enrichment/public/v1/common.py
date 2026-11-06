"""Strict public primitives owned by L2-M06."""

from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2.processing_workflow.public.v2.references import ExactRefV1


class SemanticExecutionMode(StrEnum):
    RULE_ONLY = "RULE_ONLY"
    SINGLE_AGENT = "SINGLE_AGENT"
    MULTI_AGENT_BOUNDED = "MULTI_AGENT_BOUNDED"


class SemanticSubjectKind(StrEnum):
    CANONICAL_ENTITY = "CANONICAL_ENTITY"
    DOCUMENT = "DOCUMENT"
    DOCUMENT_MENTION = "DOCUMENT_MENTION"
    RECORD = "RECORD"


class SemanticValueState(StrEnum):
    VALID = "VALID"
    MISSING = "MISSING"
    EXPLICIT_NULL = "EXPLICIT_NULL"
    EMPTY = "EMPTY"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"
    REDACTED = "REDACTED"
    CONFLICT = "CONFLICT"


class SemanticArtifactKind(StrEnum):
    SEMANTIC_METADATA = "SEMANTIC_METADATA"
    ENRICHMENT_VALUE = "ENRICHMENT_VALUE"
    ENTITY_MENTION = "ENTITY_MENTION"
    SEMANTIC_CLAIM = "SEMANTIC_CLAIM"
    RELATIONSHIP_CLAIM = "RELATIONSHIP_CLAIM"
    DERIVED_ASSESSMENT = "DERIVED_ASSESSMENT"


class SemanticSubjectRefV1(StrictContract):
    kind: SemanticSubjectKind
    reference: ExactRefV1


class ProtectedPayloadRefV1(StrictContract):
    payload_ref: str = Field(min_length=1, max_length=1024)
    payload_checksum: Sha256
    encryption_key_ref: str = Field(min_length=1, max_length=256)


class SemanticPolicyBindingV1(StrictContract):
    policy_root: Sha256
    context_root: Sha256
    schema_root: Sha256
    profile_digest: Sha256 | None = None

    @model_validator(mode="after")
    def profile_is_pinned_or_absent(self) -> Self:
        return self


ContractNameV1 = Literal[
    "data-platform.l2.m06.semantic-artifact.v1",
    "data-platform.l2.m06.conflict-record.v1",
    "data-platform.l2.m06.semantic-batch-reference.v1",
]

__all__ = [
    "ContractNameV1",
    "ExactRefV1",
    "ProtectedPayloadRefV1",
    "SemanticArtifactKind",
    "SemanticExecutionMode",
    "SemanticPolicyBindingV1",
    "SemanticSubjectKind",
    "SemanticSubjectRefV1",
    "SemanticValueState",
    "Sha256",
    "StrictContract",
]
