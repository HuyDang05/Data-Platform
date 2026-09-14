"""Version 1 operation run and worker-message contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1.contracts.sources import StrictLayer1Contract

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
_IDEMPOTENCY_PATTERN = r"^[A-Za-z0-9._:-]+$"
_SHA256_PATTERN = r"^[a-f0-9]{64}$"


class OperationFailure(StrictLayer1Contract):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    message: str = Field(min_length=1, max_length=256)
    retryable: bool


class ConnectionTestResult(StrictLayer1Contract):
    connected: Literal[True]
    database_name: str
    server_version: str = "unknown"
    tested_at: datetime

    @field_validator("tested_at")
    @classmethod
    def tested_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("tested_at must be timezone-aware")
        return value.astimezone(UTC)


class DiscoveryResult(StrictLayer1Contract):
    asset_count: int = Field(ge=0)
    changed_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)
    not_observed_count: int = Field(ge=0)


class Layer1OperationTaskV1(StrictLayer1Contract):
    schema_version: Literal["1.0"]
    producer: Literal["data-platform-api"]
    operation: Literal["connection_test", "discovery"]
    run_id: UUID
    source_id: UUID
    configuration_version: int = Field(ge=1)
    scope_version: int | None = Field(ge=1)
    environment_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    tenant_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    correlation_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=_IDEMPOTENCY_PATTERN)
    request_checksum: str = Field(pattern=_SHA256_PATTERN)
    published_at: datetime
    deadline_at: datetime

    @field_validator("published_at", "deadline_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != UTC.utcoffset(value):
            raise ValueError("timestamp must be timezone-aware UTC")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def operation_versions_are_consistent(self) -> Self:
        if self.operation == "discovery" and self.scope_version is None:
            raise ValueError("discovery requires scope_version")
        if self.operation == "connection_test" and self.scope_version is not None:
            raise ValueError("connection test requires null scope_version")
        if self.deadline_at <= self.published_at:
            raise ValueError("deadline_at must follow published_at")
        return self


class OperationRun(StrictLayer1Contract):
    schema_version: Literal["1.0"] = "1.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    run_id: UUID
    source_id: UUID
    operation: Literal["connection_test", "discovery"]
    state: Literal["queued", "running", "succeeded", "failed"]
    configuration_version: int = Field(ge=1)
    scope_version: int | None = Field(ge=1)
    correlation_id: UUID
    attempts: int = Field(ge=0, le=2)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: ConnectionTestResult | DiscoveryResult | None
    error: OperationFailure | None

    @field_validator("created_at", "started_at", "completed_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def state_payload_is_consistent(self) -> Self:
        if self.operation == "discovery" and self.scope_version is None:
            raise ValueError("discovery requires scope_version")
        if self.operation == "connection_test" and self.scope_version is not None:
            raise ValueError("connection test requires null scope_version")
        if self.state == "succeeded":
            if self.result is None or self.error is not None or self.completed_at is None:
                raise ValueError("succeeded run requires only a result")
            if self.operation == "connection_test" and not isinstance(
                self.result, ConnectionTestResult
            ):
                raise ValueError("connection test result type is invalid")
            if self.operation == "discovery" and not isinstance(self.result, DiscoveryResult):
                raise ValueError("discovery result type is invalid")
        elif self.state == "failed":
            if self.error is None or self.result is not None or self.completed_at is None:
                raise ValueError("failed run requires only an error")
        elif self.result is not None or self.error is not None or self.completed_at is not None:
            raise ValueError("active run cannot expose terminal output")
        return self
