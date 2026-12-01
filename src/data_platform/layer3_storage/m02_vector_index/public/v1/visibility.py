"""DRAFT ``VectorVisibilityPortV1``: L3-M04-commanded current-head activate/revoke with CAS.

M02 never issues a receipt or selects a head; it only applies an M04 command whose receipt is
``COMPLETED`` and whose expected prior head/projection version still match.
"""

from datetime import datetime
from typing import Literal, Protocol

from pydantic import Field

from .common import NonEmptyString, OrganizationId, SafeErrorV1, Sha256, StrictContract


class VectorVisibilityCommandV1(StrictContract):
    contract: Literal["data-platform.l3.m02.vector-visibility.v1"] = (
        "data-platform.l3.m02.vector-visibility.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["APPLY_VECTOR_VISIBILITY"] = "APPLY_VECTOR_VISIBILITY"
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


VisibilityErrorCode = Literal[
    "L3-M02-VISIBILITY-CONFLICT",
    "L3-M02-HEAD-REGRESSION",
    "L3-M02-MANIFEST-NOT-VERIFIED",
    "L3-M02-RECEIPT-MISMATCH",
    "L3-M02-TENANT-MISMATCH",
    "L3-M02-RETRYABLE-STORE",
]


class VectorVisibilityErrorV1(SafeErrorV1):
    code: VisibilityErrorCode


class VectorVisibilityResultV1(StrictContract):
    contract: Literal["data-platform.l3.m02.vector-visibility-result.v1"] = (
        "data-platform.l3.m02.vector-visibility-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["VECTOR_VISIBILITY_RESULT"] = "VECTOR_VISIBILITY_RESULT"
    command_id: NonEmptyString
    organization_id: OrganizationId
    correlation_id: NonEmptyString
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    status: Literal["APPLIED", "UNCHANGED", "FAILED"]
    projection_version: int = Field(ge=0)
    changed_membership_count: int = Field(ge=0)
    error: VectorVisibilityErrorV1 | None = None
    applied_at: datetime


class VectorVisibilityPortV1(Protocol):
    def apply(self, command: VectorVisibilityCommandV1) -> VectorVisibilityResultV1: ...


__all__ = [
    "VectorVisibilityCommandV1",
    "VectorVisibilityErrorV1",
    "VectorVisibilityPortV1",
    "VectorVisibilityResultV1",
    "VisibilityErrorCode",
]
