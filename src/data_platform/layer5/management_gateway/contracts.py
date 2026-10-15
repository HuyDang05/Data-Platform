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
