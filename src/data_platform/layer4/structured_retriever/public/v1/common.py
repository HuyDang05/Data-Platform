"""Strict shared DRAFT V1 values for L4-M03."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Text = Annotated[str, StringConstraints(min_length=1, max_length=512)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
ReferenceId = Annotated[str, StringConstraints(min_length=1, max_length=256)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
ReasonCode = Annotated[str, StringConstraints(pattern=r"^L4-M03-[A-Z0-9-]+$", max_length=128)]


class VersionedRefV1(StrictContract):
    id: Text
    version: Text
    checksum: Sha256


class ClassificationV1(StrictContract):
    level: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
    binding_ref: ReferenceId


class SafeErrorV1(StrictContract):
    code: ReasonCode
    retryable: bool
    safe_message: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class CounterV1(StrictContract):
    port_call_count: int = Field(ge=0, le=1)
    page_count: int = Field(ge=0, le=1)


__all__ = [
    "ClassificationV1",
    "CounterV1",
    "OrganizationId",
    "ReasonCode",
    "ReferenceId",
    "SafeErrorV1",
    "Sha256",
    "StrictContract",
    "Text",
    "VersionedRefV1",
]
