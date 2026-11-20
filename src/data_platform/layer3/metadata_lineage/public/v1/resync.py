from typing import Literal

from pydantic import Field

from .common import OrganizationId, StrictPublicContract, Text


class ResyncCommandV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.resync-command.v1"] = (
        "data-platform.l3.m04.resync-command.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    principal_id: Text
    purpose_code: Text
    reason_code: Text
    mode: Literal["VERIFY_ONLY", "REPAIR", "REBUILD_TEST"]
    scope_key: str | None = Field(default=None, max_length=512)
    manifest_id: str | None = Field(default=None, max_length=512)
    idempotency_key: Text


class ResyncResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.resync-result.v1"] = (
        "data-platform.l3.m04.resync-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    resync_id: Text
    state: Literal["ACCEPTED", "RUNNING", "COMPLETED", "FAILED", "REBUILD_NOT_POSSIBLE"]
    safe_error_code: str | None = Field(default=None, max_length=128)


__all__ = ["ResyncCommandV1", "ResyncResultV1"]
