"""Strict shared DRAFT V1 values for L4-M04."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Text = Annotated[str, StringConstraints(min_length=1, max_length=512)]
QueryText = Annotated[str, StringConstraints(min_length=1, max_length=8192)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
ReasonCode = Annotated[str, StringConstraints(pattern=r"^L4-M04-[A-Z0-9-]+$", max_length=128)]
Classification = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
Modality = Literal["LEXICAL", "DENSE"]
SemanticMode = Literal["LEXICAL", "DENSE", "HYBRID"]
SearchPath = Literal["EXACT", "HNSW_STRICT_ITERATIVE", "HNSW_BOUNDED_WITH_EXACT_FALLBACK"]


class VersionedRefV1(StrictContract):
    id: Text
    version: Text
    checksum: Sha256


class SafeErrorV1(StrictContract):
    code: ReasonCode
    retryable: bool
    safe_message: Annotated[str, StringConstraints(min_length=1, max_length=256)]


__all__ = [
    "Classification",
    "Modality",
    "OrganizationId",
    "QueryText",
    "ReasonCode",
    "SafeErrorV1",
    "SearchPath",
    "SemanticMode",
    "Sha256",
    "StrictContract",
    "Text",
    "VersionedRefV1",
]
