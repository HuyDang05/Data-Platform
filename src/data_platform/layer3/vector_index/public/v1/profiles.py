"""DRAFT ``VectorProfileCatalogPortV1``: which pinned profiles serve one visible manifest.

Layer 4 must prepare a query in the exact vector space L3-M02 searches, so before planning it asks
which lexical/dense profiles have vectors that are members of the bound manifest. The read uses
the same authorization and visibility checks as search and returns metadata only (roots, model
identity, counts): no text, vector or vocabulary term leaves the store.
"""

from __future__ import annotations

from typing import Literal, Protocol, Self

from pydantic import Field, model_validator

from .common import (
    AuthorizationContextV1,
    NonEmptyString,
    OrganizationId,
    SafeErrorV1,
    Sha256,
    StrictContract,
    Text,
)
from .search import VisibilityV1

ProfileErrorCode = Literal[
    "L3-M02-FORBIDDEN",
    "L3-M02-TENANT-MISMATCH",
    "L3-M02-VISIBILITY-MISMATCH",
    "L3-M02-NOT-READY",
    "L3-M02-RETRYABLE-STORE",
]


class ServingProfilesRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m02.serving-profiles.v1"] = (
        "data-platform.l3.m02.serving-profiles.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    authorization: AuthorizationContextV1
    visibility: VisibilityV1


class ServingProfileV1(StrictContract):
    kind: Literal["LEXICAL", "DENSE"]
    profile_root: Sha256
    profile_id: Text
    profile_checksum: Sha256
    dimension: int = Field(ge=1)
    vector_count: int = Field(ge=1)
    analyzer_root: Sha256 | None = None
    vocabulary_root: Sha256 | None = None
    model_id: Text | None = None
    model_revision: Text | None = None
    preprocessing_root: Sha256 | None = None

    @model_validator(mode="after")
    def coherent_kind(self) -> Self:
        lexical = (self.analyzer_root, self.vocabulary_root)
        if self.kind == "LEXICAL" and None in lexical:
            raise ValueError("lexical profile requires analyzer and vocabulary roots")
        if self.kind == "DENSE" and (
            any(item is not None for item in lexical) or not self.model_id
        ):
            raise ValueError("dense profile carries a model identity and no lexical roots")
        return self


class ServingProfilesErrorV1(SafeErrorV1):
    code: ProfileErrorCode


class ServingProfilesResultV1(StrictContract):
    contract: Literal["data-platform.l3.m02.serving-profiles-result.v1"] = (
        "data-platform.l3.m02.serving-profiles-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    status: Literal["OK", "DENIED", "NOT_READY", "FAILED"]
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    profiles: tuple[ServingProfileV1, ...] = Field(default=(), max_length=16)
    error: ServingProfilesErrorV1 | None = None

    @model_validator(mode="after")
    def honest_status(self) -> Self:
        if (self.status == "OK") == (self.error is not None):
            raise ValueError("only non-OK results carry an error")
        if self.status != "OK" and self.profiles:
            raise ValueError("failed results cannot carry profiles")
        roots = [item.profile_root for item in self.profiles]
        if len(roots) != len(set(roots)):
            raise ValueError("profiles must be unique")
        return self


class VectorProfileCatalogPortV1(Protocol):
    def describe(self, request: ServingProfilesRequestV1) -> ServingProfilesResultV1: ...


__all__ = [
    "ProfileErrorCode",
    "ServingProfileV1",
    "ServingProfilesErrorV1",
    "ServingProfilesRequestV1",
    "ServingProfilesResultV1",
    "VectorProfileCatalogPortV1",
]
