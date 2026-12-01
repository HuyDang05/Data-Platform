"""Runtime policy, schema-assignment and promotion contracts for L2-M05."""

import re
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import BasisPoints, CandidateKind, EntityType, RelationType


class ResolutionPolicyState(StrEnum):
    DRAFT = "DRAFT"
    CALIBRATING = "CALIBRATING"
    REVIEW_ONLY = "REVIEW_ONLY"
    AUTO_LINK_PROMOTED = "AUTO_LINK_PROMOTED"
    RETIRED = "RETIRED"
    REJECTED = "REJECTED"


class ResolutionFieldRole(StrEnum):
    TRUSTED_IDENTIFIER = "TRUSTED_IDENTIFIER"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    NAME = "NAME"
    ADDRESS = "ADDRESS"
    DATE_OF_BIRTH = "DATE_OF_BIRTH"
    ORDER_NUMBER = "ORDER_NUMBER"
    TICKET_NUMBER = "TICKET_NUMBER"
    CUSTOMER_REFERENCE = "CUSTOMER_REFERENCE"
    ORDER_REFERENCE = "ORDER_REFERENCE"
    EXTERNAL_REFERENCE = "EXTERNAL_REFERENCE"
    EVENT_TIME = "EVENT_TIME"
    AMOUNT = "AMOUNT"
    CURRENCY = "CURRENCY"
    SUBJECT = "SUBJECT"
    MENTION_KEY = "MENTION_KEY"


class ResolutionFieldBindingV1(StrictContract):
    role: ResolutionFieldRole
    canonical_path: str = Field(min_length=1, max_length=512)
    feature_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    block_code: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    weight_bp: BasisPoints = 0
    trusted: bool = False
    minimum_evidence: bool = False


class RelationRuleV1(StrictContract):
    relation_type: RelationType
    source_type: EntityType
    target_type: EntityType
    source_role: ResolutionFieldRole
    target_role: ResolutionFieldRole
    review_required: bool = True
    # Fallback rule: members that already carry a value for this role take no
    # part (e.g. match a guest order to a customer by phone only when the order
    # has no customer code).  Omitted when unset to keep stored checksums.
    fallback_for_role: ResolutionFieldRole | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


_ALIAS_FIELD = re.compile(r"\{([a-z][a-z0-9_]{0,31})\}")


class IdentifierAliasV1(StrictContract):
    """Deterministic rewrite of one identifier spelling into its system form.

    ``pattern`` must fully match the normalized mention and name every group
    the ``template`` uses; ``zero_pad`` left-pads a digit group to a width
    (``{"sequence": 7}`` turns ``000097`` into ``0000097``).
    """

    alias_id: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,63}$")
    pattern: str = Field(min_length=1, max_length=256)
    template: str = Field(min_length=1, max_length=128)
    zero_pad: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def template_is_bound(self) -> "IdentifierAliasV1":
        try:
            compiled = re.compile(self.pattern)
        except re.error as error:
            raise ValueError("identifier alias pattern does not compile") from error
        names = set(compiled.groupindex)
        used = set(_ALIAS_FIELD.findall(self.template))
        if not used or not used <= names:
            raise ValueError("identifier alias template must use named groups of its pattern")
        if not set(self.zero_pad) <= used or any(
            not 1 <= width <= 32 for width in self.zero_pad.values()
        ):
            raise ValueError("identifier alias padding must target template groups (1-32)")
        if _ALIAS_FIELD.sub("", self.template).count("{") or "}" in _ALIAS_FIELD.sub(
            "", self.template
        ):
            raise ValueError("identifier alias template has an unbound placeholder")
        return self

    def apply(self, value: str) -> str | None:
        """The system spelling of ``value``, or ``None`` when it does not apply."""
        match = re.fullmatch(self.pattern, value)
        if match is None:
            return None
        groups = {name: match.group(name) or "" for name in match.re.groupindex}
        for name, width in self.zero_pad.items():
            digits = groups.get(name, "")
            if not digits.isdigit():
                return None
            groups[name] = str(int(digits)).rjust(width, "0")
        alias = _ALIAS_FIELD.sub(lambda item: groups[item.group(1)], self.template)
        return None if alias == value else alias


class MentionExtractorV1(StrictContract):
    """Policy-bound, deterministic identifier mention extraction from document text.

    A document element is a span of free text, not an entity.  Each match of
    ``pattern`` in the element field at ``source_path`` becomes one
    DOCUMENT_MENTION member whose ``role`` (and the schema MENTION_KEY) carries
    the normalized identifier, with the element citation as evidence.
    """

    extractor_id: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,63}$")
    role: ResolutionFieldRole
    source_path: str = Field(default="/text", min_length=1, max_length=512)
    pattern: str = Field(min_length=1, max_length=256)
    normalization: Literal["AS_IS", "UPPER", "LOWER", "PHONE_E164"] = "AS_IS"
    # Policy-declared alternative spellings of the same identifier (e.g. a
    # document writes QH-ORD-2026-000097 for the system key QH-ORD-0000097).
    # The surface form stays the mention value and evidence; aliases are only
    # extra lookup keys for relation matching.  Omitted when empty so stored
    # assignment checksums of earlier policies do not change.
    aliases: tuple["IdentifierAliasV1", ...] = Field(
        default=(), max_length=8, exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def pattern_compiles(self) -> "MentionExtractorV1":
        try:
            compiled = re.compile(self.pattern)
        except re.error as error:
            raise ValueError("mention extractor pattern does not compile") from error
        if compiled.groups:
            raise ValueError("mention extractor patterns must not define capture groups")
        if compiled.match(""):
            raise ValueError("mention extractor pattern must not match empty text")
        return self


class EntitySchemaAssignmentV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    assignment_id: Sha256
    canonical_schema_id: str = Field(min_length=1, max_length=128)
    canonical_schema_version: str = Field(min_length=1, max_length=64)
    mapping_policy_id: str = Field(min_length=1, max_length=128)
    mapping_policy_version: str = Field(min_length=1, max_length=64)
    normalization_policy_root: Sha256 | None = None
    resolution_policy_id: str | None = Field(default=None, min_length=1, max_length=128)
    resolution_policy_version: str | None = Field(default=None, min_length=1, max_length=64)
    input_kind: str = Field(min_length=1, max_length=64)
    entity_type: EntityType
    segment_id: str = Field(min_length=1, max_length=128)
    source_id: str = Field(default="*", min_length=1, max_length=128)
    asset_id: str = Field(default="*", min_length=1, max_length=128)
    trust_segment: str = Field(default="DEFAULT", min_length=1, max_length=128)
    source_trust_rank: int = Field(default=0, ge=0, le=10_000)
    field_bindings: tuple[ResolutionFieldBindingV1, ...] = Field(min_length=1)
    relation_rules: tuple[RelationRuleV1, ...] = ()
    mention_extractors: tuple[MentionExtractorV1, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    assignment_checksum: Sha256

    @model_validator(mode="after")
    def bindings_are_unique(self) -> "EntitySchemaAssignmentV1":
        roles = [item.role for item in self.field_bindings]
        paths = [item.canonical_path for item in self.field_bindings]
        if len(roles) != len(set(roles)) or len(paths) != len(set(paths)):
            raise ValueError("schema field bindings must have unique roles and paths")
        if (self.resolution_policy_id is None) != (self.resolution_policy_version is None):
            raise ValueError("resolution policy identity and version must be assigned together")
        if self.mention_extractors:
            if self.entity_type != EntityType.DOCUMENT_MENTION:
                raise ValueError("only document-mention schemas may extract mentions")
            bound = set(roles)
            if ResolutionFieldRole.MENTION_KEY not in bound:
                raise ValueError("mention extraction requires a MENTION_KEY binding")
            if any(item.role not in bound for item in self.mention_extractors):
                raise ValueError("every extracted mention role must be bound by the schema")
            identifiers = [item.extractor_id for item in self.mention_extractors]
            if len(identifiers) != len(set(identifiers)):
                raise ValueError("mention extractor identities must be unique")
        return self


class ResolutionPolicyRecordV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    identity: Sha256
    policy_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    policy_checksum: Sha256
    state: ResolutionPolicyState
    predecessor_checksum: Sha256 | None = None
    feature_weights: tuple[tuple[str, BasisPoints], ...] = ()
    minimum_evidence_roles: tuple[ResolutionFieldRole, ...] = ()
    allowed_candidate_kinds: tuple[CandidateKind, ...] = (CandidateKind.SAME_ENTITY,)
    created_by: str = Field(default="system", min_length=1, max_length=128)
    change_reason: str = Field(default="initial registration", min_length=1, max_length=512)
    effective_from: datetime | None = None
    effective_to: datetime | None = None

    @model_validator(mode="after")
    def effective_window_is_valid(self) -> "ResolutionPolicyRecordV1":
        for value in (self.effective_from, self.effective_to):
            if value is not None and (value.tzinfo is None or value.utcoffset() is None):
                raise ValueError("policy effective timestamps must be timezone-aware")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("policy effective window is reversed")
        if self.effective_from is not None:
            object.__setattr__(self, "effective_from", self.effective_from.astimezone(UTC))
        if self.effective_to is not None:
            object.__setattr__(self, "effective_to", self.effective_to.astimezone(UTC))
        return self


class SegmentPromotionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    promotion_id: Sha256
    segment_id: str = Field(min_length=1, max_length=128)
    policy_checksum: Sha256
    evaluation_checksum: Sha256
    state: Literal["PROMOTED", "REVIEW_ONLY", "REJECTED"]
    operator_id: str = Field(min_length=1, max_length=128)
    promotion_checksum: Sha256


__all__ = [
    "EntitySchemaAssignmentV1",
    "MentionExtractorV1",
    "RelationRuleV1",
    "ResolutionFieldBindingV1",
    "ResolutionFieldRole",
    "ResolutionPolicyRecordV1",
    "ResolutionPolicyState",
    "SegmentPromotionV1",
]
