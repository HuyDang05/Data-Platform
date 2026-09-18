"""Credential resolution boundary for PostgreSQL source operations."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from data_platform.layer1.contracts.errors import ConnectorNotRegisteredError
from data_platform.layer1.domain.source import SourceType


@dataclass(frozen=True, slots=True)
class ResolvedPostgresqlCredential:
    """Ephemeral credential whose values are excluded from repr output."""

    username: str = field(repr=False)
    password: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ResolvedObjectStoreCredential:
    """Ephemeral S3-compatible credential excluded from repr output."""

    access_key_id: str = field(repr=False)
    secret_access_key: str = field(repr=False)
    session_token: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ResolvedHttpCredential:
    """Ephemeral metadata-transport headers; an empty mapping means anonymous."""

    headers: Mapping[str, str] = field(default_factory=dict, repr=False)


class CredentialResolver(Protocol):
    def resolve(self, credential_ref: str) -> ResolvedPostgresqlCredential: ...


class ObjectStoreCredentialResolver(Protocol):
    def resolve(self, credential_ref: str) -> ResolvedObjectStoreCredential: ...


class HttpCredentialResolver(Protocol):
    def resolve(self, credential_ref: str | None) -> ResolvedHttpCredential: ...


ResolvedCredential = (
    ResolvedPostgresqlCredential | ResolvedObjectStoreCredential | ResolvedHttpCredential
)
CredentialResolverLike = CredentialResolver | ObjectStoreCredentialResolver | HttpCredentialResolver


class CredentialResolverRegistry:
    """Select a typed ephemeral credential resolver without retaining resolved values."""

    def __init__(self, resolvers: Mapping[SourceType, CredentialResolverLike]) -> None:
        self._resolvers = dict(resolvers)

    def resolve(self, source_type: SourceType, credential_ref: str | None) -> ResolvedCredential:
        resolver = self._resolvers.get(source_type)
        if resolver is None:
            raise ConnectorNotRegisteredError(source_type.value)
        return resolver.resolve(credential_ref)  # type: ignore[arg-type]
