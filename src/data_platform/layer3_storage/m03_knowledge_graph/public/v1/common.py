"""Strict shared values for L3-M03 public contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ROOT_PROFILE = "L3-M03-GRAPH-ROOT-1"
MAX_PAGE_ITEMS = 500
MAX_READ_LIMIT = 100


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


NonEmptyString = Annotated[str, StringConstraints(min_length=1, max_length=512)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
EntityType = Literal["CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT_MENTION"]
RelationType = Literal[
    "PLACED", "RAISED_BY", "CONCERNS_ORDER", "MENTIONS", "COREFERS_WITH", "MENTIONS_POLICY"
]
Direction = Literal["OUTGOING", "INCOMING", "BOTH"]
MembershipState = Literal["MATERIALIZED", "CURRENT", "HISTORICAL", "REVOKED"]


def unique(values: tuple[str, ...]) -> tuple[str, ...]:
    if len(values) != len(set(values)):
        raise ValueError("values must be unique")
    return values


class AuthorizationContextV1(StrictContract):
    principal_id: NonEmptyString
    roles: tuple[NonEmptyString, ...] = Field(min_length=1)
    data_scopes: tuple[NonEmptyString, ...] = ()
    purpose_code: NonEmptyString
    policy_version: NonEmptyString

    @field_validator("roles", "data_scopes")
    @classmethod
    def unique_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return unique(values)


class EvidencePointerV1(StrictContract):
    evidence_root: Sha256
    reference_ids: tuple[NonEmptyString, ...] = Field(min_length=1, max_length=100)

    @field_validator("reference_ids")
    @classmethod
    def unique_references(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return unique(values)


class ReferenceValidationReceiptV1(StrictContract):
    receipt_id: NonEmptyString
    receipt_checksum: Sha256
    reference_set_root: Sha256


class SafeErrorV1(StrictContract):
    code: NonEmptyString
    retryable: bool
    safe_message: Annotated[str, StringConstraints(min_length=1, max_length=512)]


class GraphCapabilityV1(StrictContract):
    state: Literal[
        "READY", "NOT_CONFIGURED", "WAITING_FOR_L3_M04", "GRAPH_UNAVAILABLE", "UNSUPPORTED"
    ]
    server_version: NonEmptyString | None = None
    driver_version: NonEmptyString | None = None
    relationship_uniqueness: bool = False
    fallback: Literal["NATIVE_RELATIONSHIP_KEY", "BOUND_ENDPOINT_READBACK", "RELATION_ID_NODE"]
    safe_detail: str = Field(default="", max_length=512)


__all__ = [
    "MAX_PAGE_ITEMS",
    "MAX_READ_LIMIT",
    "ROOT_PROFILE",
    "AuthorizationContextV1",
    "Direction",
    "EntityType",
    "EvidencePointerV1",
    "GraphCapabilityV1",
    "MembershipState",
    "NonEmptyString",
    "OrganizationId",
    "ReferenceValidationReceiptV1",
    "RelationType",
    "SafeErrorV1",
    "Sha256",
    "StrictContract",
    "unique",
]
