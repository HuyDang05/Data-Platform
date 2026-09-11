"""Versioned public and queue contracts for the F000 diagnostic smoke workflow."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from data_platform.foundation.contracts.health import ApplicationBuild

CONTRACT_VERSION = "1.0"
API_PRODUCER = "data-platform-api"
WORKER_PRODUCER = "data-platform-worker"
_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
_IDEMPOTENCY_PATTERN = r"^[A-Za-z0-9._:-]+$"
_SHA256_PATTERN = r"^[a-f0-9]{64}$"


class StrictContract(BaseModel):
    """Immutable exact contract with no unknown fields."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class IdempotencyKey(StrictContract):
    value: str = Field(min_length=8, max_length=128, pattern=_IDEMPOTENCY_PATTERN)


class SmokePayload(StrictContract):
    probe: Literal["ping"]
    nonce: UUID


class SmokeRunRequest(StrictContract):
    schema_version: Literal["1.0"]
    producer: Literal["developer-cli", "contract-test"]
    payload: SmokePayload


class SmokeResult(StrictContract):
    probe: Literal["pong"]
    input_sha256: str = Field(pattern=_SHA256_PATTERN)


class SmokeFailure(StrictContract):
    code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9_]+$")
    message: str = Field(min_length=1, max_length=256)
    retryable: bool


class SmokeTaskMessageV1(StrictContract):
    schema_version: Literal["1.0"]
    producer: Literal["data-platform-api"]
    task_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=_IDEMPOTENCY_PATTERN)
    payload_checksum: str = Field(pattern=_SHA256_PATTERN)
    correlation_id: UUID
    environment_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    tenant_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    deadline_at: datetime
    published_at: datetime

    @field_validator("deadline_at", "published_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != UTC.utcoffset(value):
            raise ValueError("timestamp must be timezone-aware UTC")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def deadline_follows_publish(self) -> Self:
        if self.deadline_at <= self.published_at:
            raise ValueError("deadline_at must be after published_at")
        return self


class SmokeRunResponse(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    task_id: UUID
    state: Literal["queued", "running", "succeeded", "failed", "timed_out"]
    dispatch_state: Literal["pending", "published", "unconfirmed"]
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=_IDEMPOTENCY_PATTERN)
    input_sha256: str = Field(pattern=_SHA256_PATTERN)
    correlation_id: UUID
    environment_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    tenant_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    execution_attempt_count: int = Field(ge=0, le=5)
    dispatch_attempt_count: int = Field(ge=0)
    deadline_at: datetime
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    build: ApplicationBuild
    result: SmokeResult | None
    error: SmokeFailure | None

    @field_validator("deadline_at", "created_at", "updated_at", "completed_at")
    @classmethod
    def response_timestamps_are_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() != UTC.utcoffset(value):
            raise ValueError("timestamp must be timezone-aware UTC")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def terminal_payload_is_consistent(self) -> Self:
        if self.state == "succeeded" and (self.result is None or self.error is not None):
            raise ValueError("succeeded run requires only a result")
        if self.state in {"failed", "timed_out"} and (
            self.error is None or self.result is not None
        ):
            raise ValueError("failed or timed-out run requires only an error")
        if self.state in {"queued", "running"} and (
            self.result is not None or self.error is not None
        ):
            raise ValueError("active run cannot expose result or error")
        return self
