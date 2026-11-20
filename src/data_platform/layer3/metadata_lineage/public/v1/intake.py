from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import OrganizationId, Sha256, StrictPublicContract, Text


class ManifestIntakeRequestV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.manifest-intake.v1"] = (
        "data-platform.l3.m04.manifest-intake.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["INTAKE_PUBLISHED_MANIFEST"] = "INTAKE_PUBLISHED_MANIFEST"
    organization_id: OrganizationId
    correlation_id: Text
    trigger: Literal["EVENT", "RECONCILIATION", "RESYNC", "REBUILD_TEST"]
    event_id: str | None = Field(default=None, max_length=128)
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    idempotency_key: Text | None = None
    requested_at: datetime | None = None


class ManifestIntakeResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.manifest-intake-result.v1"] = (
        "data-platform.l3.m04.manifest-intake-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["MANIFEST_INTAKE_RESULT"] = "MANIFEST_INTAKE_RESULT"
    organization_id: OrganizationId
    correlation_id: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    job_id: Text
    status: Literal["REGISTERED", "UNCHANGED", "CONFLICT", "REJECTED"]
    error_code: str | None = Field(default=None, max_length=128)


__all__ = ["ManifestIntakeRequestV1", "ManifestIntakeResultV1"]
