"""Draft CuratedReadPortV1 DTOs and protocol."""

from __future__ import annotations

from typing import Annotated, Literal, Protocol

from pydantic import Field

from .common import (
    AuthorizationContextV1,
    NonEmptyString,
    OrganizationId,
    SafeErrorV1,
    Sha256,
    StrictContract,
)
from .write import CuratedItemV1


class CurrentVisibilityV1(StrictContract):
    mode: Literal["CURRENT"] = "CURRENT"
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: NonEmptyString
    receipt_checksum: Sha256
    projection_version: int = Field(ge=1)


class PinnedManifestVisibilityV1(StrictContract):
    mode: Literal["PINNED_MANIFEST"] = "PINNED_MANIFEST"
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    historical_access_reason: NonEmptyString | None = None


type VisibilityV1 = Annotated[
    CurrentVisibilityV1 | PinnedManifestVisibilityV1, Field(discriminator="mode")
]


class GetEntityQueryV1(StrictContract):
    query_kind: Literal["GET_ENTITY"] = "GET_ENTITY"
    entity_id: NonEmptyString
    include_members: bool = False
    include_relations: bool = False


class ListRecordsQueryV1(StrictContract):
    query_kind: Literal["LIST_RECORDS"] = "LIST_RECORDS"
    collection: NonEmptyString
    business_key: NonEmptyString | None = None
    source_record_reference: NonEmptyString | None = None
    source_asset_id: NonEmptyString | None = None


class ListFactsQueryV1(StrictContract):
    query_kind: Literal["LIST_FACTS"] = "LIST_FACTS"
    fact_key: NonEmptyString | None = None
    subject_id: NonEmptyString | None = None


class ListDocumentElementsQueryV1(StrictContract):
    query_kind: Literal["LIST_DOCUMENT_ELEMENTS"] = "LIST_DOCUMENT_ELEMENTS"
    document_id: NonEmptyString
    source_asset_id: NonEmptyString | None = None
    from_reading_order: int | None = Field(default=None, ge=1)


class ListMembersQueryV1(StrictContract):
    query_kind: Literal["LIST_MEMBERS"] = "LIST_MEMBERS"
    entity_id: NonEmptyString


class ListRelationsQueryV1(StrictContract):
    query_kind: Literal["LIST_RELATIONS"] = "LIST_RELATIONS"
    entity_id: NonEmptyString
    predicate: NonEmptyString | None = None
    direction: Literal["OUTBOUND", "INBOUND", "BOTH"]


type CuratedQueryV1 = Annotated[
    GetEntityQueryV1
    | ListRecordsQueryV1
    | ListFactsQueryV1
    | ListDocumentElementsQueryV1
    | ListMembersQueryV1
    | ListRelationsQueryV1,
    Field(discriminator="query_kind"),
]


class CuratedReadRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m01.curated-read.v1"] = (
        "data-platform.l3.m01.curated-read.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["READ_CURATED"] = "READ_CURATED"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    authorization: AuthorizationContextV1
    visibility: VisibilityV1
    query: CuratedQueryV1
    limit: int = Field(ge=1, le=500)
    cursor: str | None = Field(default=None, min_length=1, max_length=4096)


class MembershipV1(StrictContract):
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    state: Literal["CURRENT", "HISTORICAL", "REVOKED"]


class CuratedReadItemV1(StrictContract):
    body: CuratedItemV1
    membership: MembershipV1
    artifact_id: NonEmptyString
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256


class CuratedReadErrorV1(SafeErrorV1):
    code: Literal[
        "L3-M01-NOT-FOUND",
        "L3-M01-FORBIDDEN",
        "L3-M01-TENANT-MISMATCH",
        "L3-M01-VISIBILITY-MISMATCH",
        "L3-M01-CURSOR-INVALID",
        "L3-M01-NOT-READY",
    ]


class CuratedReadResponseV1(StrictContract):
    contract: Literal["data-platform.l3.m01.curated-read-result.v1"] = (
        "data-platform.l3.m01.curated-read-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CURATED_READ_RESULT"] = "CURATED_READ_RESULT"
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    status: Literal["OK", "NOT_FOUND", "DENIED", "NOT_READY", "FAILED"]
    items: tuple[CuratedReadItemV1, ...] = Field(default=(), max_length=500)
    next_cursor: str | None = Field(default=None, max_length=4096)
    error: CuratedReadErrorV1 | None = None


class CuratedReadPortV1(Protocol):
    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1: ...


__all__ = [name for name in globals() if name.endswith("V1") and not name.startswith("_")]
