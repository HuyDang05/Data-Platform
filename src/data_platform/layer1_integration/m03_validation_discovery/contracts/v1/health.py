"""Observed health contract."""

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field

from .common import StrictContract


class ObservedHealthStatus(StrEnum):
    UNKNOWN = "UNKNOWN"
    CHECKING = "CHECKING"
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNREACHABLE = "UNREACHABLE"
    AUTH_FAILED = "AUTH_FAILED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    TLS_FAILED = "TLS_FAILED"
    MISCONFIGURED = "MISCONFIGURED"
    RATE_LIMITED = "RATE_LIMITED"


class ObservedHealthV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    validation_run_id: UUID
    status: ObservedHealthStatus
    upstream_revision: int = Field(ge=1)
    observed_at: datetime
    reason_code: str | None = Field(default=None, max_length=64)
    warning_codes: tuple[str, ...] = ()
