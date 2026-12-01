"""Deterministic fixed-dimension TEST_FAKE embedding provider."""

from __future__ import annotations

import math
from hashlib import sha256

from ...domain.embeddings import EmbeddingResponseItem, ItemResultState
from ...ports.embedding import ProviderBatch, ProviderCapability, ProviderResponse


class FakeEmbeddingProvider:
    execution_kind = "TEST_FAKE"

    def __init__(self, dimension: int = 8) -> None:
        if dimension <= 0:
            raise ValueError("fake dimension must be positive")
        self.dimension = dimension
        self.fingerprint = sha256(f"m07-test-fake-embedding-v1:{dimension}".encode()).hexdigest()
        self._responses: dict[str, ProviderResponse] = {}

    def capability(self) -> ProviderCapability:
        return ProviderCapability(True, self.execution_kind, self.fingerprint)

    def embed(self, batch: ProviderBatch) -> ProviderResponse:
        if batch.profile_fingerprint != self.fingerprint:
            raise ValueError("fake profile fingerprint mismatch")
        results = []
        for item in batch.items:
            material = sha256(f"{item.item_id}:{item.input_hash}".encode()).digest()
            raw = tuple(
                (material[index % len(material)] - 127.5) / 127.5 for index in range(self.dimension)
            )
            norm = math.sqrt(sum(value * value for value in raw))
            vector = tuple(value / norm for value in raw)
            results.append(EmbeddingResponseItem(item.item_id, ItemResultState.VECTOR, vector))
        response = ProviderResponse(batch.request_id, self.fingerprint, tuple(results))
        self._responses[batch.request_id] = response
        return response

    def reconcile(self, request_id: str) -> ProviderResponse | None:
        return self._responses.get(request_id)


__all__ = ["FakeEmbeddingProvider"]
