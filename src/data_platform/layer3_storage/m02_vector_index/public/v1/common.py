"""Strict shared values for the DRAFT L3-M02 V1 public contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ROOT_PROFILE = "L3-M02-VECTOR-ROOT-1"
DENSE_DIMENSION = 1024
MAX_PAGE_ITEMS = 500
MAX_SEARCH_LIMIT = 50


class StrictContract(BaseModel):
    """Immutable contract base that rejects undeclared fields."""

    model_config = ConfigDict(extra="forbid", frozen=True)


NonEmptyString = Annotated[str, StringConstraints(min_length=1, max_length=512)]
Text = Annotated[str, StringConstraints(min_length=1, max_length=1024)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Classification = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
GroupKind = Literal["CHUNK_SETS", "EMBEDDING_SETS"]
SearchPath = Literal["EXACT", "HNSW_STRICT_ITERATIVE", "HNSW_BOUNDED_WITH_EXACT_FALLBACK"]


def _unique(values: tuple[str, ...]) -> tuple[str, ...]:
    if len(values) != len(set(values)):
        raise ValueError("values must be unique")
    return values


class AuthorizationContextV1(StrictContract):
    """Trusted Layer 4 context; caller-supplied identifiers alone are never authority."""

    principal_id: NonEmptyString
    roles: tuple[NonEmptyString, ...] = Field(min_length=1)
    data_scopes: tuple[NonEmptyString, ...] = ()
    purpose_code: NonEmptyString
    policy_version: NonEmptyString

    @field_validator("roles", "data_scopes")
    @classmethod
    def unique_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique(values)


class ReferenceValidationReceiptV1(StrictContract):
    """L3-M04-issued receipt proving the page's evidence/source references were validated."""

    receipt_id: Text
    receipt_checksum: Sha256
    reference_set_root: Sha256


class SafeErrorV1(StrictContract):
    code: NonEmptyString
    retryable: bool
    safe_message: Annotated[str, StringConstraints(min_length=1, max_length=512)]


class SearchFilterV1(StrictContract):
    """Supported business filters; all are applied inside the store query."""

    asset_ids: tuple[NonEmptyString, ...] = Field(default=(), max_length=100)
    document_ids: tuple[NonEmptyString, ...] = Field(default=(), max_length=100)
    document_types: tuple[NonEmptyString, ...] = Field(default=(), max_length=32)
    classifications: tuple[Classification, ...] = Field(default=(), max_length=4)

    @field_validator("asset_ids", "document_ids", "document_types", "classifications")
    @classmethod
    def unique_filter_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique(values)


class EvidencePointerV1(StrictContract):
    citation_map_id: NonEmptyString
    citation_map_version: int = Field(ge=1)
    citation_checksum: Sha256
    evidence_reference_ids: tuple[NonEmptyString, ...] = Field(min_length=1)

    @field_validator("evidence_reference_ids")
    @classmethod
    def unique_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _unique(values)


__all__ = [
    "DENSE_DIMENSION",
    "MAX_PAGE_ITEMS",
    "MAX_SEARCH_LIMIT",
    "ROOT_PROFILE",
    "AuthorizationContextV1",
    "Classification",
    "EvidencePointerV1",
    "GroupKind",
    "NonEmptyString",
    "OrganizationId",
    "ReferenceValidationReceiptV1",
    "SafeErrorV1",
    "SearchFilterV1",
    "SearchPath",
    "Sha256",
    "StrictContract",
    "Text",
]
