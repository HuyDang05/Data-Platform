"""Validation and discovery result contracts."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import AdapterPinV1, StrictContract


class ValidationRunStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class DiscoveryRunStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ValidationStepName(StrEnum):
    CONFIG_SYNTAX = "CONFIG_SYNTAX"
    SECRET_RESOLUTION = "SECRET_RESOLUTION"  # noqa: S105 - public validation-step name
    DNS_NETWORK = "DNS_NETWORK"
    TLS_HANDSHAKE = "TLS_HANDSHAKE"
    AUTHENTICATION = "AUTHENTICATION"
    AUTHORIZATION = "AUTHORIZATION"
    PROTOCOL_CAPABILITY = "PROTOCOL_CAPABILITY"


class ValidationStepResultV1(StrictContract):
    name: ValidationStepName
    order: int = Field(ge=1, le=7)
    status: Literal["PENDING", "RUNNING", "PASSED", "FAILED", "SKIPPED"]
    started_at: datetime | None
    completed_at: datetime | None
    attempt_count: int = Field(ge=0)
    evidence: dict[str, Any]
    truncated: bool
    original_size: int = Field(ge=0)
    error_code: str | None = Field(default=None, max_length=64)


class ValidationResultV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    validation_run_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    config_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    adapter_pin: AdapterPinV1
    policy_version: str = Field(min_length=1, max_length=64)
    status: ValidationRunStatus
    steps: tuple[ValidationStepResultV1, ...] = Field(max_length=7)
    observed_health: str
    error_code: str | None = Field(default=None, max_length=64)
    requested_at: datetime
    completed_at: datetime | None
    request_id: UUID
    correlation_id: UUID

    @model_validator(mode="after")
    def completed_has_seven_ordered_steps(self) -> ValidationResultV1:
        is_terminal_execution = self.status in {
            ValidationRunStatus.SUCCEEDED,
            ValidationRunStatus.FAILED,
        }
        if is_terminal_execution and tuple(step.order for step in self.steps) != tuple(range(1, 8)):
            raise ValueError("completed validation must contain seven ordered steps")
        return self


class CoverageV1(StrictContract):
    completed_scopes: tuple[str, ...] = ()
    unresolved_scopes: tuple[str, ...] = ()
    accepted_pages: int = Field(ge=0)
    accepted_items: int = Field(ge=0)
    warning_codes: tuple[str, ...] = ()
    partial_reason: str | None = Field(default=None, max_length=64)


class DiscoveryResultV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    discovery_run_id: UUID
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    validation_run_id: UUID
    config_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    adapter_pin: AdapterPinV1
    policy_version: str = Field(min_length=1, max_length=64)
    status: DiscoveryRunStatus
    attempt: int = Field(ge=1)
    coverage: CoverageV1
    candidate_id: UUID | None
    change_type: Literal["INITIAL", "NO_CHANGE", "NON_BREAKING", "BREAKING", "CONFIG_ONLY"] | None
    error_code: str | None = Field(default=None, max_length=64)
    requested_at: datetime
    completed_at: datetime | None
    request_id: UUID
    correlation_id: UUID
