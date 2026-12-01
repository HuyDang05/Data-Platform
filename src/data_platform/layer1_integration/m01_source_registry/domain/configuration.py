"""Immutable configuration snapshots and compatibility rules."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.endpoints import Endpoint
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    CredentialType,
    SourceType,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import (
    SourceRegistryError,
    validation_error,
)
from data_platform.layer1_integration.m01_source_registry.domain.scopes import Scope

ALLOWED_CREDENTIALS: dict[SourceType, frozenset[CredentialType]] = {
    SourceType.POSTGRESQL: frozenset(
        {CredentialType.USERNAME_PASSWORD, CredentialType.X509_CLIENT_CERT}
    ),
    SourceType.MONGODB: frozenset(
        {CredentialType.USERNAME_PASSWORD, CredentialType.X509_CLIENT_CERT}
    ),
    SourceType.S3_COMPATIBLE: frozenset(
        {CredentialType.ACCESS_KEY_SECRET, CredentialType.TEMPORARY_SESSION}
    ),
    SourceType.GOOGLE_DRIVE: frozenset(
        {CredentialType.OAUTH2_REFRESH_TOKEN, CredentialType.SERVICE_ACCOUNT}
    ),
    SourceType.REST_OPENAPI: frozenset(
        {
            CredentialType.NONE,
            CredentialType.API_KEY_HEADER,
            CredentialType.API_KEY_QUERY,
            CredentialType.HTTP_BASIC,
            CredentialType.BEARER_TOKEN,
            CredentialType.OAUTH2_CLIENT_CREDENTIALS,
        }
    ),
    SourceType.MCP_SERVER: frozenset(
        {CredentialType.NONE, CredentialType.BEARER_TOKEN, CredentialType.OAUTH2}
    ),
}


@dataclass(frozen=True, slots=True)
class CredentialBinding:
    reference_id: UUID
    credential_type: CredentialType
    revision: str

    def __post_init__(self) -> None:
        if not self.revision.strip():
            raise validation_error(
                "L1-INVALID-CREDENTIAL-REFERENCE",
                "credential revision is required",
                "credential_ref_id",
            )


@dataclass(frozen=True, slots=True)
class AdapterPin:
    key: str
    version: str
    checksum: str

    def __post_init__(self) -> None:
        if not all(value.strip() for value in (self.key, self.version, self.checksum)):
            raise validation_error(
                "L1-INVALID-ADAPTER-PIN", "adapter pin is incomplete", "adapter_pin"
            )


@dataclass(frozen=True, slots=True)
class SourceConfiguration:
    source_type: SourceType
    endpoint: Endpoint
    scope: Scope
    credential: CredentialBinding
    tls_profile_ref: str | None = None
    adapter_pin: AdapterPin | None = None
    discovery_policy: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.credential.credential_type not in ALLOWED_CREDENTIALS[self.source_type]:
            raise SourceRegistryError(
                "L1-CREDENTIAL-TYPE-UNSUPPORTED",
                "credential type is incompatible with source type",
                status=422,
                field_path="credential_ref_id",
            )
        if self.tls_profile_ref is not None and not self.tls_profile_ref.strip():
            raise validation_error(
                "L1-INVALID-TLS-PROFILE", "tls_profile_ref must not be blank", "tls_profile_ref"
            )
        object.__setattr__(self, "discovery_policy", MappingProxyType(dict(self.discovery_policy)))
