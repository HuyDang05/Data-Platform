"""Framework-neutral application inputs and persisted decision records."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.configuration import AdapterPin
from data_platform.layer1_integration.m01_source_registry.domain.endpoints import Endpoint
from data_platform.layer1_integration.m01_source_registry.domain.enums import SourceType
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OwnerId,
    SourceKey,
)
from data_platform.layer1_integration.m01_source_registry.domain.scopes import Scope


@dataclass(frozen=True, slots=True)
class AccessContext:
    organization_id: str
    principal_id: str
    roles: frozenset[str]
    request_id: UUID
    correlation_id: UUID


@dataclass(frozen=True, slots=True)
class CommandMetadata:
    context: AccessContext
    idempotency_key: str
    occurred_at: datetime
    if_match: str | None = None

    def __post_init__(self) -> None:
        if not 1 <= len(self.idempotency_key) <= 128:
            raise ValueError("idempotency_key must be 1-128 characters")


@dataclass(frozen=True, slots=True)
class ConfigurationInput:
    source_type: SourceType
    endpoint: Endpoint
    scope: Scope
    credential_ref_id: UUID
    tls_profile_ref: str | None = None
    adapter_pin: AdapterPin | None = None
    discovery_policy: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class RegisterSourceInput:
    source_key: SourceKey
    display_name: DisplayName
    configuration: ConfigurationInput
    technical_owner_id: OwnerId
    business_owner_id: OwnerId | None
    change_summary: str = "Initial registration"


@dataclass(frozen=True, slots=True)
class CommandResult:
    status_code: int
    body: dict[str, Any]
    etag: str | None = None
    location: str | None = None
    replayed: bool = False


@dataclass(frozen=True, slots=True)
class CommandReceipt:
    organization_id: str
    command_kind: str
    idempotency_key: str
    request_hash: str
    result: CommandResult
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ArchiveConfirmationRecord:
    confirmation_id: UUID
    organization_id: str
    source_id: UUID
    token_digest: str
    expires_at: datetime
    issued_by: str
    consumed_at: datetime | None = None
    consumed_by: str | None = None
