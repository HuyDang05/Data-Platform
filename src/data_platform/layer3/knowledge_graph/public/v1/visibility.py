"""M04-commanded graph visibility CAS contract."""

from __future__ import annotations

from typing import Literal, Protocol, Self

from pydantic import Field, model_validator

from .common import NonEmptyString, OrganizationId, SafeErrorV1, Sha256, StrictContract


class GraphVisibilityCommandV1(StrictContract):
    contract: Literal["data-platform.l3.m03.graph-visibility.v1"] = (
        "data-platform.l3.m03.graph-visibility.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    command_id: NonEmptyString
    command_checksum: Sha256
    action: Literal["ACTIVATE", "REVOKE"]
    scope_key: NonEmptyString
    manifest_id: NonEmptyString
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    completed_receipt_id: NonEmptyString
    completed_receipt_checksum: Sha256
    expected_previous_manifest_version: int | None = Field(default=None, ge=1)
    expected_projection_version: int = Field(ge=0)


class GraphVisibilityResultV1(StrictContract):
    status: Literal["APPLIED", "UNCHANGED", "STALE", "REJECTED"]
    projection_version: int = Field(ge=0)
    changed_membership_count: int = Field(ge=0)
    error: SafeErrorV1 | None = None

    @model_validator(mode="after")
    def error_matches_status(self) -> Self:
        if (self.status in {"STALE", "REJECTED"}) != (self.error is not None):
            raise ValueError("stale/rejected visibility results require a safe error")
        return self


class GraphVisibilityPortV1(Protocol):
    def apply(self, command: GraphVisibilityCommandV1) -> GraphVisibilityResultV1: ...


__all__ = ["GraphVisibilityCommandV1", "GraphVisibilityPortV1", "GraphVisibilityResultV1"]
