"""Problem-details convention for Layer 2 public boundaries."""

from typing import Annotated
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import StrictContract

ErrorCodeV1 = Annotated[str, Field(pattern=r"^L2-[A-Z0-9]+(?:-[A-Z0-9]+)*$")]


class ProblemDetailsV1(StrictContract):
    type: str = Field(pattern=r"^urn:data-platform:problem:[a-z0-9-]+$")
    title: str = Field(min_length=1, max_length=160)
    status: int = Field(ge=400, le=599)
    code: ErrorCodeV1
    detail: str = Field(min_length=1, max_length=2048)
    instance: str | None = Field(default=None, max_length=2048)
    correlation_id: UUID
    retryable: bool = False


__all__ = ["ErrorCodeV1", "ProblemDetailsV1"]
