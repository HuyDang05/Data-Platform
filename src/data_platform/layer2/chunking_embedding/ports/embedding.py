"""Provider-neutral embedding boundary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from ..domain.embeddings import EmbeddingRequestItem, EmbeddingResponseItem


@dataclass(frozen=True, slots=True)
class ProviderCapability:
    available: bool
    execution_kind: str
    profile_fingerprint: str | None
    blocker: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderBatch:
    request_id: str
    profile_fingerprint: str
    items: tuple[EmbeddingRequestItem, ...]
    deadline: datetime


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    request_id: str
    profile_fingerprint: str
    items: tuple[EmbeddingResponseItem, ...]


class EmbeddingProviderPort(Protocol):
    def capability(self) -> ProviderCapability: ...
    def embed(self, batch: ProviderBatch) -> ProviderResponse: ...
    def reconcile(self, request_id: str) -> ProviderResponse | None: ...


__all__ = ["EmbeddingProviderPort", "ProviderBatch", "ProviderCapability", "ProviderResponse"]
