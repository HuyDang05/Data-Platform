"""Secret-free M01 configuration snapshot consumed by M03 operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class OperationalSourceConfigV1:
    organization_id: str
    source_id: UUID
    config_version_id: UUID
    config_version_no: int
    config_hash: str
    source_type: str
    source_lifecycle: str
    endpoint: dict[str, Any]
    scope: dict[str, Any]
    credential_ref_id: UUID
    tls_profile_ref: str | None
    adapter_pin: dict[str, Any]
    upstream_revision: int
