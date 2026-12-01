from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import OrganizationId, StrictPublicContract, Text

#: Most recent sync jobs reported with the status (one job per synced manifest version).
MAX_SYNC_JOBS = 20


class SyncStoreProgressV1(StrictPublicContract):
    """Route counts of one store within one sync job (a route writes one artifact)."""

    store_module: Literal["L3-M01", "L3-M02", "L3-M03"]
    total: int = Field(ge=0)
    verified: int = Field(ge=0)
    pending: int = Field(ge=0)
    failed: int = Field(ge=0)


class SyncJobProgressV1(StrictPublicContract):
    """Progress of materializing one M08 manifest version into the Layer 3 stores."""

    job_id: Text
    scope_key: str = Field(max_length=512)
    manifest_id: str = Field(max_length=512)
    manifest_version: int = Field(ge=1)
    state: str = Field(max_length=32)
    phase: str | None = Field(default=None, max_length=16)
    planned_entry_count: int = Field(ge=0)
    stores: tuple[SyncStoreProgressV1, ...] = Field(default=(), max_length=3)
    created_at: datetime
    updated_at: datetime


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
    jobs: tuple[SyncJobProgressV1, ...] = Field(default=(), max_length=MAX_SYNC_JOBS)


__all__ = [
    "MAX_SYNC_JOBS",
    "StatusQueryV1",
    "StatusResultV1",
    "SyncJobProgressV1",
    "SyncStoreProgressV1",
]
