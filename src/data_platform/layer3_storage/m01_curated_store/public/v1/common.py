"""Strict shared values for the draft L3-M01 V1 public contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


class StrictContract(BaseModel):
    """Immutable contract base that rejects undeclared fields."""

    model_config = ConfigDict(extra="forbid", frozen=True)


NonEmptyString = Annotated[str, StringConstraints(min_length=1, max_length=512)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
ReferenceId = Annotated[str, StringConstraints(min_length=1, max_length=256)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class ClassificationV1(StrictContract):
    level: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
    binding_ref: ReferenceId


class AuthorizationContextV1(StrictContract):
    principal_id: NonEmptyString
    roles: tuple[NonEmptyString, ...] = Field(min_length=1)
    data_scopes: tuple[NonEmptyString, ...] = ()
    purpose_code: NonEmptyString
    policy_version: NonEmptyString

    @field_validator("roles", "data_scopes")
    @classmethod
    def unique_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("values must be unique")
        return values


class ReferenceValidationReceiptV1(StrictContract):
    receipt_id: ReferenceId
    receipt_checksum: Sha256
    reference_set_root: Sha256


class SafeErrorV1(StrictContract):
    code: NonEmptyString
    retryable: bool
    safe_message: Annotated[str, StringConstraints(min_length=1, max_length=512)]


__all__ = [
    "AuthorizationContextV1",
    "ClassificationV1",
    "NonEmptyString",
    "OrganizationId",
    "ReferenceId",
    "ReferenceValidationReceiptV1",
    "SafeErrorV1",
    "Sha256",
    "StrictContract",
]
