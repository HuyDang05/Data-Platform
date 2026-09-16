"""Allowlisted local S3-compatible credential resolver."""

from __future__ import annotations

from typing import Protocol

from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.contracts.errors import ConfigurationError


class SecretValue(Protocol):
    def get_secret_value(self) -> str: ...


class LocalObjectStoreCredentialConfiguration(Protocol):
    @property
    def pdf_readonly_credential_ref(self) -> str: ...

    def pdf_readonly_access_key(self) -> SecretValue: ...

    def pdf_readonly_secret_key(self) -> SecretValue: ...


class LocalObjectStoreCredentialResolver:
    """Resolve only the reviewed PDF demo reference and never retain plaintext in repr."""

    def __init__(self, settings: LocalObjectStoreCredentialConfiguration) -> None:
        self._settings = settings

    def resolve(self, credential_ref: str) -> ResolvedObjectStoreCredential:
        if credential_ref != self._settings.pdf_readonly_credential_ref:
            raise ConfigurationError("Credential reference is not available")
        try:
            access_key = self._settings.pdf_readonly_access_key().get_secret_value()
            secret_key = self._settings.pdf_readonly_secret_key().get_secret_value()
        except (OSError, ValueError):
            raise ConfigurationError("Credential reference is not available") from None
        return ResolvedObjectStoreCredential(
            access_key_id=access_key,
            secret_access_key=secret_key,
        )
