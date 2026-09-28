"""Closed common fields shared by all Layer 2 v1 contracts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StrictLayer2V1Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Layer2ErrorEnvelope(StrictLayer2V1Contract):
    error_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    message: str = Field(min_length=1, max_length=512)
    correlation_id: str
    details: dict[str, Any] | None = None
