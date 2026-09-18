"""Anonymous HTTP metadata credentials for OpenAPI document acquisition."""

from __future__ import annotations

from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.contracts.errors import ConfigurationError


class LocalHttpCredentialResolver:
    """Resolve optional HTTP metadata credentials without retaining secrets."""

    def resolve(self, credential_ref: str | None) -> ResolvedHttpCredential:
        if credential_ref is None:
            return ResolvedHttpCredential()
        raise ConfigurationError("Credential reference is not available")
