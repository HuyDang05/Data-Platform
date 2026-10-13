"""Strict management and Layer 2 API schemas."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AcceptedRun(ApiModel):
    run_id: UUID
    status: Literal["QUEUED"] = "QUEUED"


class ActionResult(ApiModel):
    resource_id: UUID
    status: str = Field(min_length=1, max_length=32)


class PublishRequest(ApiModel):
    config_version_id: UUID
    acknowledge_breaking_change: bool = False


class PublishReceipt(ApiModel):
    candidate_id: UUID
    manifest_id: UUID | None = None
    reference_id: UUID | None = None
    change_type: str
    replayed: bool = False


class SafePage(ApiModel):
    items: tuple[dict[str, Any], ...]
    next_cursor: str | None = None


class ResolveRequest(ApiModel):
    capabilities: tuple[str, ...] = Field(min_length=1)


class AllowedActions(ApiModel):
    actions: tuple[str, ...] = ()
    blocked_gates: tuple[str, ...] = ()
