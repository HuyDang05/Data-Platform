"""Strict public primitives for the DRAFT L4-M07 V1 contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1, max_length=1024)]
Sha256 = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]
Classification = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
OwnerCategory = Literal[
    "L4_M01",
    "L4_M02",
    "L4_M03",
    "L4_M04",
    "L4_M05",
    "L4_M06",
    "L4_M07",
    "L4_M08",
    "PLATFORM",
]


class StrictContract(BaseModel):
    """Base for immutable contracts that reject producer drift."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class VersionedRefV1(StrictContract):
    id: Text
    version: int = Field(ge=1)
    checksum: Sha256


class SnapshotBindingV1(StrictContract):
    binding_ref: Text
    organization_id: Text
    scope_key: Text
    selector_mode: Literal["CURRENT", "PINNED_MANIFEST"]
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: Text
    receipt_checksum: Sha256


class SafeErrorV1(StrictContract):
    code: Annotated[str, Field(pattern=r"^L4-M07-[A-Z0-9-]+$", max_length=128)]
    retryable: bool
    owner_category: OwnerCategory


__all__ = [
    "Classification",
    "OwnerCategory",
    "SafeErrorV1",
    "Sha256",
    "SnapshotBindingV1",
    "StrictContract",
    "Text",
    "VersionedRefV1",
]
