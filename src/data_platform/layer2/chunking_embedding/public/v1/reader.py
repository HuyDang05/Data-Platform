"""Tenant-authorized exact M07 reader protocols."""

from collections.abc import Callable
from typing import Any, Literal, Protocol, cast

from pydantic import Field

from .batches import ChunkPageV1, ChunkSetManifestV1
from .chunks import ChunkCitationMapV1, DocumentChunkV1
from .common import ExactRefV1, Sha256, StrictContract
from .embeddings import EmbeddingDescriptorV1


class AuthorizationContextV1(StrictContract):
    principal_id: str = Field(min_length=1, max_length=128)
    organization_id: str = Field(min_length=1, max_length=64)
    purpose: str = Field(min_length=1, max_length=64)
    current_policy_revision: str = Field(min_length=1, max_length=128)


class ChunkSetReadRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    chunk_set_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    collection_root: Sha256
    cursor: str | None = Field(default=None, max_length=4096)
    limit: int = Field(default=100, ge=1, le=500)
    authorization: AuthorizationContextV1


class ExactChunkReadRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    chunk_ref: ExactRefV1
    authorization: AuthorizationContextV1


class CitationResolveRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    chunk_ref: ExactRefV1
    citation_map_ref: ExactRefV1
    authorization: AuthorizationContextV1


class EmbeddingDescriptorReadRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    descriptor_ref: ExactRefV1
    authorization: AuthorizationContextV1


class VectorPayloadOpenRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    descriptor_ref: ExactRefV1
    vector_ref: ExactRefV1
    expected_profile_root: Sha256
    authorization: AuthorizationContextV1


class VectorPayloadHandleV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    payload_ref: str = Field(min_length=1, max_length=1024)
    payload_checksum: Sha256
    media_type: Literal["application/vnd.data-platform.float32-le"] = (
        "application/vnd.data-platform.float32-le"
    )


class ChunkEmbeddingReaderV1(Protocol):
    def resolve_chunk_set(self, request: ChunkSetReadRequestV1) -> ChunkSetManifestV1: ...

    def read_chunk_page(self, request: ChunkSetReadRequestV1) -> ChunkPageV1: ...

    def read_chunk(self, request: ExactChunkReadRequestV1) -> DocumentChunkV1: ...

    def resolve_citation(self, request: CitationResolveRequestV1) -> ChunkCitationMapV1: ...

    def read_embedding_descriptor(
        self, request: EmbeddingDescriptorReadRequestV1
    ) -> EmbeddingDescriptorV1: ...

    def open_vector_payload(self, request: VectorPayloadOpenRequestV1) -> VectorPayloadHandleV1: ...


class AuthorizedChunkEmbeddingReader:
    """Facade that performs current authorization before invoking exact loaders."""

    def __init__(
        self,
        *,
        authorize: Callable[[AuthorizationContextV1, str], None],
        loaders: dict[str, Callable[[Any], Any]],
    ) -> None:
        self._authorize, self._loaders = authorize, loaders

    def _read(self, operation: str, request: Any) -> Any:
        if request.organization_id != request.authorization.organization_id:
            raise PermissionError("access denied")
        self._authorize(request.authorization, operation)
        loader = self._loaders.get(operation)
        if loader is None:
            raise RuntimeError(f"M07 reader operation unavailable: {operation}")
        return loader(request)

    def resolve_chunk_set(self, request: ChunkSetReadRequestV1) -> ChunkSetManifestV1:
        return cast(ChunkSetManifestV1, self._read("resolve_chunk_set", request))

    def read_chunk_page(self, request: ChunkSetReadRequestV1) -> ChunkPageV1:
        return cast(ChunkPageV1, self._read("read_chunk_page", request))

    def read_chunk(self, request: ExactChunkReadRequestV1) -> DocumentChunkV1:
        return cast(DocumentChunkV1, self._read("read_chunk", request))

    def resolve_citation(self, request: CitationResolveRequestV1) -> ChunkCitationMapV1:
        return cast(ChunkCitationMapV1, self._read("resolve_citation", request))

    def read_embedding_descriptor(
        self, request: EmbeddingDescriptorReadRequestV1
    ) -> EmbeddingDescriptorV1:
        return cast(EmbeddingDescriptorV1, self._read("read_embedding_descriptor", request))

    def open_vector_payload(self, request: VectorPayloadOpenRequestV1) -> VectorPayloadHandleV1:
        return cast(VectorPayloadHandleV1, self._read("open_vector_payload", request))


__all__ = [
    "AuthorizationContextV1",
    "AuthorizedChunkEmbeddingReader",
    "ChunkEmbeddingReaderV1",
    "ChunkSetReadRequestV1",
    "CitationResolveRequestV1",
    "EmbeddingDescriptorReadRequestV1",
    "ExactChunkReadRequestV1",
    "VectorPayloadHandleV1",
    "VectorPayloadOpenRequestV1",
]
