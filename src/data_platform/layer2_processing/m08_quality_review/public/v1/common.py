"""Strict primitives shared by L2-M08 public contracts."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

NonEmpty = Annotated[str, Field(min_length=1, max_length=256)]
ReasonCode = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_-]{2,127}$")]


class ExactRefV1(StrictContract):
    id: NonEmpty
    version: int = Field(ge=1)
    checksum: Sha256


class PagedSetRefV1(StrictContract):
    set_id: NonEmpty
    count: int = Field(ge=0)
    root: Sha256


class ActorAttestationV1(StrictContract):
    principal_id: NonEmpty
    roles: tuple[str, ...] = Field(min_length=1)
    scope_ref: ExactRefV1


__all__ = ["ActorAttestationV1", "ExactRefV1", "NonEmpty", "PagedSetRefV1", "ReasonCode"]
