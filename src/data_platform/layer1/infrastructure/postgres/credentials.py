"""Allowlisted local CRM credential resolver."""

from __future__ import annotations

from typing import Protocol

from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.contracts.errors import ConfigurationError


class SecretValue(Protocol):
    def get_secret_value(self) -> str: ...


class LocalCredentialConfiguration(Protocol):
    @property
    def crm_user(self) -> str: ...

    def crm_password(self) -> SecretValue: ...


class LocalCredentialResolver:
    """Resolve only the reviewed demo reference and never retain plaintext."""

    def __init__(self, settings: LocalCredentialConfiguration) -> None:
        self._settings = settings

    def resolve(self, credential_ref: str) -> ResolvedPostgresqlCredential:
        if credential_ref != "local://crm-demo":
            raise ConfigurationError("Credential reference is not available")
        try:
            password = self._settings.crm_password().get_secret_value()
        except (OSError, ValueError):
            raise ConfigurationError("Credential reference is not available") from None
        return ResolvedPostgresqlCredential(username=self._settings.crm_user, password=password)
