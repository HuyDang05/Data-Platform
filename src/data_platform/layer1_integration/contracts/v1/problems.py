"""Reviewed Layer 1 Problem Details contract."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SourceRegistryErrorCode(StrEnum):
    SOURCE_KEY_DUPLICATE = "L1-SOURCE-KEY-DUPLICATE"
    SECRET_IN_CONFIG = "L1-SECRET-IN-CONFIG"  # noqa: S105 -- public error code
    IDEMPOTENCY_CONFLICT = "L1-IDEMPOTENCY-CONFLICT"
    VERSION_CONFLICT = "L1-VERSION-CONFLICT"
    CREDENTIAL_TYPE_UNSUPPORTED = "L1-CREDENTIAL-TYPE-UNSUPPORTED"
    PUBLISH_PRECONDITION_FAILED = "L1-PUBLISH-PRECONDITION-FAILED"
    SOURCE_ARCHIVED = "L1-SOURCE-ARCHIVED"
    FORBIDDEN = "L1-FORBIDDEN"


class ViolationV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field_path: str = Field(max_length=128)
    rule_id: str = Field(max_length=64)
    rejected_value: str | int | float | bool | None = None


class ProblemDetailsV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = "1.0"
    type: str
    title: str = Field(max_length=128)
    status: int = Field(ge=400, le=599)
    detail: str = Field(max_length=256)
    instance: str | None = Field(default=None, max_length=256)
    error_code: SourceRegistryErrorCode
    retryable: bool
    request_id: UUID
    correlation_id: UUID
    violations: list[ViolationV1] = Field(default_factory=list)
    current_etag: str | None = Field(default=None, max_length=128)
    failed_gates: list[str] = Field(default_factory=list)
