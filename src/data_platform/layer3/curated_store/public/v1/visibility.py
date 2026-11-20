"""Draft CuratedVisibilityPortV1 DTOs and protocol."""

from datetime import datetime
from typing import Literal, Protocol

from pydantic import Field

from .common import NonEmptyString, OrganizationId, SafeErrorV1, Sha256, StrictContract


class CuratedVisibilityCommandV1(StrictContract):
    contract: Literal["data-platform.l3.m01.curated-visibility.v1"] = (
        "data-platform.l3.m01.curated-visibility.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["APPLY_CURATED_VISIBILITY"] = "APPLY_CURATED_VISIBILITY"
    command_id: NonEmptyString
    command_checksum: Sha256
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    action: Literal["ACTIVATE_HEAD", "REVOKE_HEAD"]
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    receipt_id: NonEmptyString
    receipt_checksum: Sha256
    receipt_state: Literal["COMPLETED"] = "COMPLETED"
    expected_previous_manifest_version: int | None = Field(default=None, ge=1)
    expected_projection_version: int = Field(ge=0)
    issued_at: datetime


class CuratedVisibilityErrorV1(SafeErrorV1):
    code: Literal[
        "L3-M01-VISIBILITY-CONFLICT",
        "L3-M01-HEAD-REGRESSION",
        "L3-M01-MANIFEST-NOT-VERIFIED",
        "L3-M01-RECEIPT-MISMATCH",
        "L3-M01-TENANT-MISMATCH",
        "L3-M01-RETRYABLE-STORE",
    ]


class CuratedVisibilityResultV1(StrictContract):
    contract: Literal["data-platform.l3.m01.curated-visibility-result.v1"] = (
        "data-platform.l3.m01.curated-visibility-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["CURATED_VISIBILITY_RESULT"] = "CURATED_VISIBILITY_RESULT"
    command_id: NonEmptyString
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    status: Literal["APPLIED", "UNCHANGED", "FAILED"]
    projection_version: int = Field(ge=0)
    changed_membership_count: int = Field(ge=0)
    error: CuratedVisibilityErrorV1 | None = None
    applied_at: datetime


class CuratedVisibilityPortV1(Protocol):
    def apply(self, command: CuratedVisibilityCommandV1) -> CuratedVisibilityResultV1: ...


__all__ = [
    "CuratedVisibilityCommandV1",
    "CuratedVisibilityErrorV1",
    "CuratedVisibilityPortV1",
    "CuratedVisibilityResultV1",
]
