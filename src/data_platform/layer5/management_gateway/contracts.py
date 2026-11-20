"""Strict browser-safe gateway transport contracts."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProblemDetails(StrictModel):
    type: str
    title: str
    status: Literal[403, 404, 409, 422, 503]
    code: str
    detail: str | None = None
    correlation_id: UUID


class Page(StrictModel):
    items: list[dict[str, Any]]
    next_cursor: str | None = None


class CommandRequest(StrictModel):
    source_id: UUID | None = None
    config_version_id: UUID | None = None
    candidate_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class AcceptedCommand(StrictModel):
    resource_id: UUID
    status: Literal["QUEUED"] = "QUEUED"


class Layer3StatusView(StrictModel):
    capability: Literal[
        "NOT_CONFIGURED", "NOT_MIGRATED", "WAITING_FOR_DEPENDENCY", "DEGRADED", "AVAILABLE"
    ]
    queue_depth: int = Field(ge=0)
    retryable_jobs: int = Field(ge=0)
    integrity_failures: int = Field(ge=0)
    publish_to_receipt_lag_ms: int | None = Field(default=None, ge=0)
    publish_to_current_lag_ms: int | None = Field(default=None, ge=0)
    store_health: dict[str, Literal["NOT_CONFIGURED", "UP", "DEGRADED", "DOWN"]]
    safe_error_codes: tuple[str, ...] = ()


class Layer3ResyncRequest(StrictModel):
    mode: Literal["VERIFY_ONLY", "REPAIR", "REBUILD_TEST"]
    reason_code: str = Field(min_length=1, max_length=128)
    scope_key: str | None = Field(default=None, max_length=512)
    manifest_id: str | None = Field(default=None, max_length=512)


class Layer3ResyncAccepted(StrictModel):
    resync_id: str
    state: Literal["ACCEPTED", "RUNNING", "COMPLETED", "FAILED", "REBUILD_NOT_POSSIBLE"]
    safe_error_code: str | None = None
