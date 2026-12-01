"""DRAFT ``VectorSearchPortV1``: independent, read-only lexical (A) or dense (B) top-k.

Layer 4 sends a prepared query (a 1024-D dense vector or lexical term weights under the exact
vocabulary/profile) — never raw query text — and owns any hybrid/RRF composition.
"""

from __future__ import annotations

from typing import Annotated, Literal, Protocol

from pydantic import Field, model_validator

from .common import (
    DENSE_DIMENSION,
    MAX_SEARCH_LIMIT,
    AuthorizationContextV1,
    Classification,
    EvidencePointerV1,
    NonEmptyString,
    OrganizationId,
    SafeErrorV1,
    SearchFilterV1,
    SearchPath,
    Sha256,
    StrictContract,
    Text,
)


class CurrentVisibilityV1(StrictContract):
    """M04-resolved current token; it must equal M02's local current projection."""

    mode: Literal["CURRENT"] = "CURRENT"
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: NonEmptyString
    receipt_checksum: Sha256
    projection_version: int = Field(ge=1)


class PinnedManifestVisibilityV1(StrictContract):
    """Explicit historical pin; requires an authorized audit role and a reason."""

    mode: Literal["PINNED_MANIFEST"] = "PINNED_MANIFEST"
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    historical_access_reason: NonEmptyString


type VisibilityV1 = Annotated[
    CurrentVisibilityV1 | PinnedManifestVisibilityV1, Field(discriminator="mode")
]


class DenseQueryV1(StrictContract):
    mode: Literal["DENSE"] = "DENSE"
    values: tuple[float, ...] = Field(min_length=DENSE_DIMENSION, max_length=DENSE_DIMENSION)
    dimension: Literal[1024] = 1024
    normalization: Literal["L2"] = "L2"
    distance_metric: Literal["COSINE"] = "COSINE"
    query_checksum: Sha256 | None = None


class QueryTermWeightV1(StrictContract):
    term_id: int = Field(ge=0)
    weight: float


class LexicalQueryV1(StrictContract):
    mode: Literal["LEXICAL"] = "LEXICAL"
    vocabulary_root: Sha256
    weights: tuple[QueryTermWeightV1, ...] = Field(min_length=1, max_length=1000)
    query_checksum: Sha256

    @model_validator(mode="after")
    def unique_terms(self) -> LexicalQueryV1:
        ids = [item.term_id for item in self.weights]
        if len(ids) != len(set(ids)):
            raise ValueError("lexical query term ids must be unique")
        return self


type SearchQueryV1 = Annotated[DenseQueryV1 | LexicalQueryV1, Field(discriminator="mode")]


class VectorSearchRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m02.vector-search.v1"] = (
        "data-platform.l3.m02.vector-search.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["SEARCH_VECTOR_INDEX"] = "SEARCH_VECTOR_INDEX"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    authorization: AuthorizationContextV1
    visibility: VisibilityV1
    profile_root: Sha256
    query: SearchQueryV1
    filter: SearchFilterV1 = Field(default_factory=SearchFilterV1)
    limit: int = Field(ge=1, le=MAX_SEARCH_LIMIT)
    requested_path: Literal["AUTO", "EXACT"] = "AUTO"


class VectorSearchHitV1(StrictContract):
    rank: int = Field(ge=1)
    score: float
    chunk_id: Text
    chunk_version: int = Field(ge=1)
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    profile_root: Sha256
    membership_state: Literal["CURRENT", "HISTORICAL"] = "CURRENT"
    classification: Classification
    asset_id: Text | None = None
    document_id: Text | None = None
    document_type: Text | None = None
    citation: EvidencePointerV1


SearchErrorCode = Literal[
    "L3-M02-FORBIDDEN",
    "L3-M02-TENANT-MISMATCH",
    "L3-M02-VISIBILITY-MISMATCH",
    "L3-M02-PROFILE-MISMATCH",
    "L3-M02-QUERY-INVALID",
    "L3-M02-NOT-READY",
    "L3-M02-RETRYABLE-STORE",
]


class VectorSearchErrorV1(SafeErrorV1):
    code: SearchErrorCode


class VectorSearchResponseV1(StrictContract):
    contract: Literal["data-platform.l3.m02.vector-search-result.v1"] = (
        "data-platform.l3.m02.vector-search-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["VECTOR_SEARCH_RESULT"] = "VECTOR_SEARCH_RESULT"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    status: Literal["OK", "DENIED", "NOT_READY", "FAILED"]
    mode: Literal["DENSE", "LEXICAL"]
    profile_root: Sha256
    search_path: SearchPath
    eligible_count: int | None = Field(default=None, ge=0)
    hits: tuple[VectorSearchHitV1, ...] = Field(default=(), max_length=MAX_SEARCH_LIMIT)
    error: VectorSearchErrorV1 | None = None

    @model_validator(mode="after")
    def honest_status(self) -> VectorSearchResponseV1:
        if (self.status == "OK") == (self.error is not None):
            raise ValueError("only non-OK results carry an error")
        if self.status != "OK" and self.hits:
            raise ValueError("denied or failed results cannot carry hits")
        if [hit.rank for hit in self.hits] != list(range(1, len(self.hits) + 1)):
            raise ValueError("hit ranks must be dense and ordered")
        return self


class VectorSearchPortV1(Protocol):
    def search(self, request: VectorSearchRequestV1) -> VectorSearchResponseV1: ...


__all__ = [
    "CurrentVisibilityV1",
    "DenseQueryV1",
    "LexicalQueryV1",
    "PinnedManifestVisibilityV1",
    "QueryTermWeightV1",
    "SearchErrorCode",
    "SearchQueryV1",
    "VectorSearchErrorV1",
    "VectorSearchHitV1",
    "VectorSearchPortV1",
    "VectorSearchRequestV1",
    "VectorSearchResponseV1",
    "VisibilityV1",
]
