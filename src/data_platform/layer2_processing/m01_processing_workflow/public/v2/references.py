"""Exact, role-bound references for generation-aware Layer 2 commands."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

ExactOwner = Literal[
    "L2-M01",
    "L2-M03",
    "L2-M04",
    "L2-M05",
    "L2-M06",
    "L2-M07",
    "L2-M08",
]


class InputRole(StrEnum):
    NORMALIZATION_BATCH = "NORMALIZATION_BATCH"
    ENTITY_RESOLUTION_BATCH = "ENTITY_RESOLUTION_BATCH"
    CONTEXT_SET = "CONTEXT_SET"
    POLICY_BUNDLE = "POLICY_BUNDLE"
    SCHEMA_ASSIGNMENT = "SCHEMA_ASSIGNMENT"
    MODEL_PROFILE = "MODEL_PROFILE"
    SEMANTIC_BATCH = "SEMANTIC_BATCH"
    CHUNK_POLICY = "CHUNK_POLICY"
    EMBEDDING_PROFILE = "EMBEDDING_PROFILE"
    ACCESS_POLICY = "ACCESS_POLICY"
    QUALITY_RULE_BUNDLE = "QUALITY_RULE_BUNDLE"
    PRODUCER_SET = "PRODUCER_SET"
    REVIEW_EFFECT_SET = "REVIEW_EFFECT_SET"
    FINAL_MANIFEST = "FINAL_MANIFEST"


class ExactRefV1(StrictContract):
    owner: ExactOwner
    kind: str = Field(min_length=1, max_length=64)
    organization_id: str = Field(min_length=1, max_length=64)
    object_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    schema_name: str = Field(min_length=3, max_length=128)
    schema_version: str = Field(pattern=r"^\d+\.\d+$")
    checksum: Sha256


class RoleBoundRefV1(StrictContract):
    role: InputRole
    reference: ExactRefV1


class ModuleInputBundleV1(StrictContract):
    contract: Literal["data-platform.l2.module-input-bundle.v1"] = (
        "data-platform.l2.module-input-bundle.v1"
    )
    organization_id: str = Field(min_length=1, max_length=64)
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    snapshot_id: UUID
    inputs: tuple[RoleBoundRefV1, ...] = Field(min_length=1, max_length=64)
    context_root: Sha256 | None = None
    policy_root: Sha256 | None = None
    input_root: Sha256

    @model_validator(mode="after")
    def exact_tenant_and_roles(self) -> Self:
        roles = [item.role for item in self.inputs]
        if len(set(roles)) != len(roles):
            raise ValueError("input roles must be unique")
        if any(item.reference.organization_id != self.organization_id for item in self.inputs):
            raise ValueError("all exact inputs must belong to the command organization")
        return self

    def require(self, role: InputRole) -> ExactRefV1:
        for item in self.inputs:
            if item.role == role:
                return item.reference
        raise ValueError(f"required input role is missing: {role}")


class GenerationFenceV1(StrictContract):
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    input_root: Sha256
    fencing_token: int = Field(ge=1)


__all__ = [
    "ExactOwner",
    "ExactRefV1",
    "GenerationFenceV1",
    "InputRole",
    "ModuleInputBundleV1",
    "RoleBoundRefV1",
]
