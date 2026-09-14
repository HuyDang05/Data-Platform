"""Source registry identities and lifecycle rules."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from data_platform.layer1.domain.scope import DiscoveryScope


class SourceType(StrEnum):
    POSTGRESQL = "POSTGRESQL"


class SourceLifecycle(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"


class SourceHealth(StrEnum):
    UNKNOWN = "UNKNOWN"
    HEALTHY = "HEALTHY"
    UNHEALTHY = "UNHEALTHY"


class SslMode(StrEnum):
    DISABLE = "disable"
    PREFER = "prefer"
    REQUIRE = "require"


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


def normalize_source_name(value: str) -> tuple[str, str]:
    display_name = unicodedata.normalize("NFKC", value).strip()
    if not 1 <= len(display_name) <= 128:
        raise ValueError("source name must contain 1-128 characters")
    return display_name, display_name.casefold()


def normalize_host(value: str) -> str:
    normalized = value.strip().lower().rstrip(".")
    if not 1 <= len(normalized) <= 253 or any(character.isspace() for character in normalized):
        raise ValueError("host is invalid")
    return normalized


def logical_endpoint_fingerprint(host: str, port: int, database_name: str) -> str:
    normalized_host = normalize_host(host)
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if not 1 <= len(database_name) <= 63:
        raise ValueError("database_name must contain 1-63 characters")
    canonical = json.dumps(
        [SourceType.POSTGRESQL.value, normalized_host, port, database_name],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True, slots=True)
class SourceConfiguration:
    id: UUID
    tenant_id: str
    source_id: UUID
    version_number: int
    host: str
    port: int
    database_name: str
    credential_ref: str
    ssl_mode: SslMode
    endpoint_fingerprint: str
    created_by: str
    created_at: datetime

    @classmethod
    def create(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        version_number: int,
        host: str,
        port: int,
        database_name: str,
        credential_ref: str,
        ssl_mode: SslMode,
        created_by: str,
        created_at: datetime,
        configuration_id: UUID | None = None,
    ) -> SourceConfiguration:
        normalized_host = normalize_host(host)
        if version_number < 1:
            raise ValueError("configuration version must be positive")
        if not 1 <= len(credential_ref.strip()) <= 256:
            raise ValueError("credential_ref must contain 1-256 characters")
        _aware(created_at, "created_at")
        fingerprint = logical_endpoint_fingerprint(normalized_host, port, database_name)
        return cls(
            id=configuration_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            version_number=version_number,
            host=normalized_host,
            port=port,
            database_name=database_name,
            credential_ref=credential_ref.strip(),
            ssl_mode=ssl_mode,
            endpoint_fingerprint=fingerprint,
            created_by=created_by,
            created_at=created_at,
        )


@dataclass(frozen=True, slots=True)
class RegisteredSource:
    id: UUID
    tenant_id: str
    source_type: SourceType
    display_name: str
    normalized_name: str
    description: str | None
    logical_endpoint_fingerprint: str
    lifecycle: SourceLifecycle
    health: SourceHealth
    current_configuration_version: int
    current_scope_version: int
    latest_connection_run_id: UUID | None
    latest_discovery_run_id: UUID | None
    first_created_at: datetime
    updated_at: datetime
    row_version: int

    @classmethod
    def register(
        cls,
        *,
        tenant_id: str,
        name: str,
        endpoint_fingerprint: str,
        created_at: datetime,
        description: str | None = None,
        source_id: UUID | None = None,
    ) -> RegisteredSource:
        display_name, normalized_name = normalize_source_name(name)
        _aware(created_at, "created_at")
        if description is not None and len(description) > 1024:
            raise ValueError("description must not exceed 1024 characters")
        if len(endpoint_fingerprint) != 64:
            raise ValueError("endpoint fingerprint must be SHA-256")
        return cls(
            id=source_id or uuid4(),
            tenant_id=tenant_id,
            source_type=SourceType.POSTGRESQL,
            display_name=display_name,
            normalized_name=normalized_name,
            description=description,
            logical_endpoint_fingerprint=endpoint_fingerprint,
            lifecycle=SourceLifecycle.DRAFT,
            health=SourceHealth.UNKNOWN,
            current_configuration_version=1,
            current_scope_version=1,
            latest_connection_run_id=None,
            latest_discovery_run_id=None,
            first_created_at=created_at,
            updated_at=created_at,
            row_version=1,
        )

    def with_configuration(
        self, configuration: SourceConfiguration, *, now: datetime
    ) -> RegisteredSource:
        _aware(now, "updated_at")
        if configuration.tenant_id != self.tenant_id or configuration.source_id != self.id:
            raise ValueError("configuration must belong to source tenant")
        if configuration.version_number != self.current_configuration_version + 1:
            raise ValueError("configuration version must be the next version")
        return replace(
            self,
            logical_endpoint_fingerprint=configuration.endpoint_fingerprint,
            lifecycle=SourceLifecycle.DRAFT,
            health=SourceHealth.UNKNOWN,
            current_configuration_version=configuration.version_number,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def with_scope(self, scope: DiscoveryScope, *, now: datetime) -> RegisteredSource:
        """Advance only the discovery boundary; connection eligibility remains valid."""
        _aware(now, "updated_at")
        if scope.tenant_id != self.tenant_id or scope.source_id != self.id:
            raise ValueError("scope must belong to source tenant")
        if scope.version_number != self.current_scope_version + 1:
            raise ValueError("scope version must be the next version")
        return replace(
            self,
            current_scope_version=scope.version_number,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def with_connection_result(
        self,
        *,
        configuration_version: int,
        run_id: UUID,
        succeeded: bool,
        now: datetime,
    ) -> RegisteredSource:
        _aware(now, "updated_at")
        if configuration_version != self.current_configuration_version:
            return self
        return replace(
            self,
            lifecycle=SourceLifecycle.ACTIVE if succeeded else self.lifecycle,
            health=SourceHealth.HEALTHY if succeeded else SourceHealth.UNHEALTHY,
            latest_connection_run_id=run_id,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def with_discovery_result(self, *, run_id: UUID, now: datetime) -> RegisteredSource:
        """Advance the pointer only after a complete canonical snapshot is published."""
        _aware(now, "updated_at")
        return replace(
            self,
            latest_discovery_run_id=run_id,
            updated_at=now,
            row_version=self.row_version + 1,
        )
