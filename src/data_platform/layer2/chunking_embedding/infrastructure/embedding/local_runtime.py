"""Configured pinned development-local embedding adapter."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from ...ports.embedding import ProviderBatch, ProviderCapability, ProviderResponse


class LocalRuntimeEmbeddingProvider:
    execution_kind = "DEVELOPMENT_LOCAL"

    def __init__(
        self,
        runner: Callable[[ProviderBatch], ProviderResponse] | None,
        *,
        profile_fingerprint: str,
        runtime_revision: str,
        available: bool = True,
    ) -> None:
        self._runner = runner
        self.fingerprint = profile_fingerprint
        self.runtime_revision = runtime_revision
        self._available = available and callable(runner)
        self._responses: dict[str, ProviderResponse] = {}

    def capability(self) -> ProviderCapability:
        blocker = None if self._available else "PINNED_LOCAL_RUNTIME_UNAVAILABLE"
        return ProviderCapability(
            self._available,
            self.execution_kind,
            self.fingerprint if self._available else None,
            blocker,
        )

    def embed(self, batch: ProviderBatch) -> ProviderResponse:
        if not self._available or self._runner is None:
            raise RuntimeError("pinned local embedding runtime is unavailable")
        if batch.deadline.tzinfo is None or datetime.now(UTC) >= batch.deadline:
            raise TimeoutError("embedding deadline exceeded")
        if batch.profile_fingerprint != self.fingerprint:
            raise ValueError("local profile fingerprint mismatch")
        response = self._runner(batch)
        if not isinstance(response, ProviderResponse) or response.request_id != batch.request_id:
            raise ValueError("local runtime returned an unbound response")
        self._responses[batch.request_id] = response
        return response

    def reconcile(self, request_id: str) -> ProviderResponse | None:
        return self._responses.get(request_id)


__all__ = ["LocalRuntimeEmbeddingProvider"]
