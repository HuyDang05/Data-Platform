"""Strict public primitives for the DRAFT L4-M08 V1 contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")]
Sha256 = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]
ReasonCode = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Z][A-Z0-9_:-]*$")]
ContractVersion = Annotated[str, Field(pattern=r"^[1-9][0-9]*\.[0-9]+$")]


class StrictContract(BaseModel):
    """Immutable public contract that rejects producer drift."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class VersionedRefV1(StrictContract):
    id: Text
    version: int = Field(ge=1)
    checksum: Sha256


class SafeErrorV1(StrictContract):
    code: Annotated[str, Field(pattern=r"^L4-M08-[A-Z0-9-]+$", max_length=128)]
    retryable: bool = False
    correlation_id: Text


EvidenceClassification = Literal["LOCAL_CANDIDATE", "REAL_SAME_SHA"]

__all__ = [
    "ContractVersion",
    "EvidenceClassification",
    "ReasonCode",
    "SafeErrorV1",
    "Sha256",
    "StrictContract",
    "Text",
    "VersionedRefV1",
]
