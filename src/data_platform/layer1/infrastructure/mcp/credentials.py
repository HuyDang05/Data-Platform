"""Ephemeral MCP metadata-transport credentials."""

from __future__ import annotations

from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.contracts.errors import ConfigurationError


class LocalMcpCredentialResolver:
    """Resolve optional MCP transport credentials without retaining secrets."""

    def resolve(self, credential_ref: str | None) -> ResolvedHttpCredential:
        if credential_ref is None:
            return ResolvedHttpCredential()
        raise ConfigurationError("Credential reference is not available")
