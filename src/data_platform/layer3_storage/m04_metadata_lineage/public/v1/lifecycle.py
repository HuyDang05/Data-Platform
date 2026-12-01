"""Owner-driven manifest lifecycle command (supersede/revoke) and the reconciliation sync."""

from typing import Literal

from pydantic import Field

from .common import OrganizationId, StrictPublicContract, Text


class ManifestLifecycleCommandV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.lifecycle-command.v1"] = (
        "data-platform.l3.m04.lifecycle-command.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    lifecycle: Literal["SUPERSEDED", "REVOKED"]


class ManifestLifecycleResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.lifecycle-result.v1"] = (
        "data-platform.l3.m04.lifecycle-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    status: Literal["APPLIED", "UNCHANGED", "UNKNOWN_MANIFEST"]
    job_state: str | None = Field(default=None, max_length=32)
    cancelled_dispatches: int = Field(default=0, ge=0)


class ManifestSyncCommandV1(StrictPublicContract):
    """``full`` restarts the cursor from the beginning (periodic safety rescan)."""

    contract: Literal["data-platform.l3.m04.manifest-sync.v1"] = (
        "data-platform.l3.m04.manifest-sync.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    full: bool = False


__all__ = ["ManifestLifecycleCommandV1", "ManifestLifecycleResultV1", "ManifestSyncCommandV1"]
