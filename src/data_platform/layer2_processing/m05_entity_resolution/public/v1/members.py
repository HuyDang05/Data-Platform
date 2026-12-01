"""Immutable exact-version M04 member references."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import EntityType


class EntityMemberVersionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["ENTITY_MEMBER_VERSION"] = "ENTITY_MEMBER_VERSION"
    organization_id: str = Field(min_length=1, max_length=64)
    logical_member_id: Sha256 | None = None
    member_version_id: Sha256
    entity_type: EntityType
    canonical_schema_id: str | None = Field(default=None, max_length=128)
    canonical_schema_version: str | None = Field(default=None, max_length=64)
    normalized_output_id: Sha256
    normalized_output_version: int = Field(ge=1)
    normalized_output_checksum: Sha256
    document_element_id: str | None = Field(default=None, max_length=512)
    document_version_id: Sha256 | None = None
    citation_locator_id: str | None = Field(default=None, max_length=512)
    document_reading_order: int | None = Field(default=None, ge=1)
    mention_type: str | None = Field(default=None, max_length=128)
    normalized_identifier_checksum: Sha256 | None = None
    evidence_root: Sha256
    normalization_policy_root: Sha256 | None = None
    source_id: str | None = Field(default=None, max_length=128)
    asset_id: str | None = Field(default=None, max_length=128)
    manifest_id: str | None = Field(default=None, max_length=128)
    manifest_version: int | None = Field(default=None, ge=1)
    trust_segment: str | None = Field(default=None, max_length=128)
    lifecycle_state: Literal["ACTIVE", "SUPERSEDED", "TOMBSTONED"] = "ACTIVE"
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    predecessor_member_version_id: Sha256 | None = None
    successor_member_version_id: Sha256 | None = None
    member_checksum: Sha256

    @field_validator("valid_from", "valid_to")
    @classmethod
    def validity_is_aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("validity must be timezone-aware")
        return None if value is None else value.astimezone(UTC)

    @model_validator(mode="after")
    def mention_preserves_citation(self) -> "EntityMemberVersionV1":
        is_mention = self.entity_type == EntityType.DOCUMENT_MENTION
        if is_mention != (
            self.document_element_id is not None and self.citation_locator_id is not None
        ):
            raise ValueError("document mentions require element and citation; records forbid them")
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("validity range is reversed")
        return self


__all__ = ["EntityMemberVersionV1"]
