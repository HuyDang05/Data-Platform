"""Strict shared DRAFT V1 values for L4-M05."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


class StrictContract(BaseModel):
    """Immutable boundary DTO that rejects unknown input."""

    model_config = ConfigDict(extra="forbid", frozen=True)


Text = Annotated[str, StringConstraints(min_length=1, max_length=512)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
ReasonCode = Annotated[str, StringConstraints(pattern=r"^L4-M05-[A-Z0-9-]+$", max_length=128)]
EntityType = Literal["CUSTOMER", "ORDER", "TICKET_COMPLAINT", "DOCUMENT_MENTION"]
RelationType = Literal[
    "PLACED", "RAISED_BY", "CONCERNS_ORDER", "MENTIONS", "COREFERS_WITH", "MENTIONS_POLICY"
]
Direction = Literal["OUTGOING", "INCOMING", "BOTH"]
MembershipState = Literal["CURRENT", "HISTORICAL"]
TraversalOrientation = Literal["FORWARD", "REVERSE"]
EvidenceCompleteness = Literal[
    "COMPLETE", "NODE_POINTERS_ONLY", "EDGE_POINTER_MISSING", "LINEAGE_PENDING"
]


class VersionedRefV1(StrictContract):
    id: Text
    version: Text
    checksum: Sha256


class SafeErrorV1(StrictContract):
    code: ReasonCode
    retryable: bool
    safe_message: Annotated[str, StringConstraints(min_length=1, max_length=512)]


__all__ = [
    "Direction",
    "EntityType",
    "EvidenceCompleteness",
    "MembershipState",
    "OrganizationId",
    "ReasonCode",
    "RelationType",
    "SafeErrorV1",
    "Sha256",
    "StrictContract",
    "Text",
    "TraversalOrientation",
    "VersionedRefV1",
]
