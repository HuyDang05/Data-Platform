"""Versioned conditional semantic graph mapping contract."""

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import EntityType, NonEmptyString, RelationType, Sha256, StrictContract


class SemanticMappingDescriptorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    mapping_id: NonEmptyString
    mapping_version: int = Field(ge=1)
    mapping_root: Sha256
    active: bool = False
    artifact_kinds: tuple[NonEmptyString, ...] = Field(min_length=1, max_length=20)
    semantic_key_pattern: NonEmptyString
    schema_root: Sha256
    policy_root: Sha256
    result_kind: Literal["RELATION_BINDING", "ENTITY", "RELATION"]
    result_entity_type: EntityType | None = None
    result_relation_type: RelationType | None = None
    subject_types: tuple[EntityType, ...] = Field(min_length=1)
    object_types: tuple[EntityType, ...] = Field(min_length=1)
    requires_complete_evidence: Literal[True] = True
    approval_reference: NonEmptyString | None = None

    @model_validator(mode="after")
    def complete_result(self) -> Self:
        if self.active and self.approval_reference is None:
            raise ValueError("active semantic mappings require approval")
        if self.result_kind == "ENTITY" and self.result_entity_type is None:
            raise ValueError("entity mapping requires result_entity_type")
        if (
            self.result_kind in {"RELATION", "RELATION_BINDING"}
            and self.result_relation_type is None
        ):
            raise ValueError("relation mapping requires result_relation_type")
        return self


__all__ = ["SemanticMappingDescriptorV1"]
