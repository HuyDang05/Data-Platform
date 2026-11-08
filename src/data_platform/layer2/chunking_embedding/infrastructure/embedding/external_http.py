"""Optional external embedding adapter; disabled and fail-closed by default."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlparse

from ...ports.embedding import ProviderBatch, ProviderCapability, ProviderResponse


class ExternalEmbeddingProvider:
    execution_kind = "REAL_MODEL"

    def __init__(
        self,
        *,
        endpoint: str,
        allowed_hosts: frozenset[str],
        profile_fingerprint: str,
        transport: Callable[[str, ProviderBatch], ProviderResponse] | None = None,
        enabled: bool = False,
    ) -> None:
        host = urlparse(endpoint).hostname
        self.endpoint = endpoint
        self.fingerprint = profile_fingerprint
        self._transport = transport
        self._enabled = enabled and host in allowed_hosts and callable(transport)
        self._responses: dict[str, ProviderResponse] = {}

    def capability(self) -> ProviderCapability:
        blocker = None if self._enabled else "EXTERNAL_PROVIDER_DISABLED_OR_NOT_ALLOWLISTED"
        return ProviderCapability(
            self._enabled, self.execution_kind, self.fingerprint if self._enabled else None, blocker
        )

    def embed(self, batch: ProviderBatch) -> ProviderResponse:
        if not self._enabled or self._transport is None:
            raise RuntimeError("external embedding provider is unavailable")
        response = self._transport(self.endpoint, batch)
        if not isinstance(response, ProviderResponse) or response.request_id != batch.request_id:
            raise ValueError("external response is not bound to the request")
        self._responses[batch.request_id] = response
        return response

    def reconcile(self, request_id: str) -> ProviderResponse | None:
        return self._responses.get(request_id)


__all__ = ["ExternalEmbeddingProvider"]
