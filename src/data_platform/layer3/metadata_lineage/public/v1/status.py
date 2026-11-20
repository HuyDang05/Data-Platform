from typing import Literal

from pydantic import Field

from .common import OrganizationId, StrictPublicContract, Text


class StatusQueryV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.status-query.v1"] = (
        "data-platform.l3.m04.status-query.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    principal_id: Text
    purpose_code: Text
    scope_key: str | None = Field(default=None, max_length=512)
    manifest_id: str | None = Field(default=None, max_length=512)


class StatusResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.status-result.v1"] = (
        "data-platform.l3.m04.status-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    capability: Literal[
        "NOT_CONFIGURED", "NOT_MIGRATED", "WAITING_FOR_DEPENDENCY", "DEGRADED", "AVAILABLE"
    ]
    queue_depth: int = Field(ge=0)
    retryable_jobs: int = Field(ge=0)
    integrity_failures: int = Field(ge=0)
    publish_to_receipt_lag_ms: int | None = Field(default=None, ge=0)
    publish_to_current_lag_ms: int | None = Field(default=None, ge=0)
    store_health: dict[str, Literal["NOT_CONFIGURED", "UP", "DEGRADED", "DOWN"]]
    safe_error_codes: tuple[str, ...] = Field(default=(), max_length=100)


__all__ = ["StatusQueryV1", "StatusResultV1"]
