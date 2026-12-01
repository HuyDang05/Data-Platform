from typing import Literal

from pydantic import Field

from .common import OrganizationId, Sha256, StrictPublicContract, Text


class HeadReadRequestV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.head-read.v1"] = "data-platform.l3.m04.head-read.v1"
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    scope_key: Text
    correlation_id: Text
    principal_id: Text
    purpose_code: Text
    expected_head_token: str | None = Field(default=None, max_length=4096)


class HeadReadResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.head-read-result.v1"] = (
        "data-platform.l3.m04.head-read-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    scope_key: Text
    status: Literal["CURRENT", "NOT_READY", "REVOKED", "NOT_FOUND", "DENIED"]
    manifest_id: str | None = Field(default=None, max_length=512)
    manifest_version: int | None = Field(default=None, ge=1)
    manifest_checksum: Sha256 | None = None
    receipt_id: str | None = Field(default=None, max_length=512)
    receipt_checksum: Sha256 | None = None
    head_token: str | None = Field(default=None, max_length=4096)
    store_projection_versions: dict[str, int] = Field(default_factory=dict)
    safe_error_code: str | None = Field(default=None, max_length=128)


__all__ = ["HeadReadRequestV1", "HeadReadResultV1"]
