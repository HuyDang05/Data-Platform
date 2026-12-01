"""Ports of the end-to-end M07 step (read -> chunk -> embed -> persist -> seal).

Upstream modules are reached only through their published public readers,
which the composition root adapts to these protocols.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol


class CollectionStore(Protocol):
    def get(self, collection: str, organization_id: str, identity: str) -> Any | None: ...
    def get_many(
        self, collection: str, organization_id: str, identities: Sequence[str]
    ) -> dict[str, Any]: ...
    def append(self, collection: str, organization_id: str, identity: str, value: Any) -> None: ...
    def append_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None: ...
    def upsert(self, collection: str, organization_id: str, identity: str, value: Any) -> None: ...
    def upsert_many(
        self, collection: str, organization_id: str, values: Sequence[tuple[str, Any]]
    ) -> None: ...
    def list_prefixed(
        self, collection: str, organization_id: str, prefix: str
    ) -> dict[str, Any]: ...
    def count(self, collection: str, organization_id: str, prefix: str = "") -> int: ...


class StoreUnitOfWork(Protocol):
    store: CollectionStore

    def __enter__(self) -> StoreUnitOfWork: ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self) -> None: ...


class StoreUnitOfWorkFactory(Protocol):
    def __call__(self) -> StoreUnitOfWork: ...


class ChunkingInputReaderPort(Protocol):
    """M04 ordered chunking view (``ChunkingInputReadRequestV2`` -> page)."""

    def read_chunking_page(self, request: Any) -> Any: ...


class SemanticReaderPort(Protocol):
    """M06 sealed batch reader (resolve, ACCEPTED_ONLY pages, bodies, payloads)."""

    def resolve(self, request: Any) -> Any: ...
    def read_page(self, request: Any) -> Any: ...
    def read_artifacts(
        self, organization_id: str, references: Sequence[Any]
    ) -> tuple[Any, ...]: ...
    def read_payloads(
        self, organization_id: str, payload_checksums: Sequence[str]
    ) -> dict[str, Any]: ...


class PolicyCatalogPort(Protocol):
    def current(self, organization_id: str) -> Any: ...
    def document(self, organization_id: str, checksum: str) -> dict[str, Any]: ...


class TokenCounterPort(Protocol):
    tokenizer_id: str
    fingerprint: str

    def count(self, text: str) -> int: ...
    def tokenize(self, text: str, *, add_special_tokens: bool = False) -> Any: ...


class DenseEncoderPort(Protocol):
    """A pinned dense embedding model (profile B).  Composed only when configured."""

    profile_id: str
    fingerprint: str
    dimension: int
    execution_kind: str

    def encode_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...
    def encode_query(self, text: str) -> Sequence[float]: ...


__all__ = [
    "ChunkingInputReaderPort",
    "CollectionStore",
    "DenseEncoderPort",
    "PolicyCatalogPort",
    "SemanticReaderPort",
    "StoreUnitOfWork",
    "StoreUnitOfWorkFactory",
    "TokenCounterPort",
]
