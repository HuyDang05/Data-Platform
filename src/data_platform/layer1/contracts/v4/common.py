"""Closed common fields shared by all Layer 1 v4 contracts."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictLayer1V4Contract(BaseModel):
    """Immutable contract base preventing accidental wire-shape expansion."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class V4ErrorEnvelope(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    message: str = Field(min_length=1, max_length=256)
    retryable: bool
    details: dict[str, Any] | None = None
