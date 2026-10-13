"""Layer 1 Problem Details v2 with an extensible reviewed catalog."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from ..v1.common import StrictContract
from ..v1.publication import ReferenceRevokeOutcomeV2


class ProblemDetailsV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    catalog_version: Literal["layer1-errors-2.0"] = "layer1-errors-2.0"
    type: str = Field(max_length=2048)
    title: str = Field(min_length=1, max_length=200)
    status: int = Field(ge=400, le=599)
    detail: str = Field(min_length=1, max_length=1000)
    instance: str | None = Field(default=None, max_length=2048)
    error_code: str = Field(pattern=r"^L1-[A-Z0-9-]+$", max_length=64)
    retryable: bool
    request_id: UUID
    correlation_id: UUID
    incident_id: str | None = Field(default=None, max_length=128)
    failed_gates: tuple[str, ...] = ()


__all__ = ["ProblemDetailsV2", "ReferenceRevokeOutcomeV2"]
