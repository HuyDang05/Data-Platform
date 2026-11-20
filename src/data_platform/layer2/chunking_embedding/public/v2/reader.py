"""``ChunkEmbeddingMaterializationReaderV2`` protocol and fail-closed authorized facade."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, Protocol, cast

from pydantic import Field

from .chunks import ChunkMaterializationPageV2
from .common import (
    MATERIALIZATION_CONSUMER,
    MATERIALIZATION_PURPOSE,
    MaterializationAuthorizationV2,
    MaterializationReadError,
    MaterializationRequestV2,
    OrganizationId,
    Sha256,
    StrictContractV2,
    Text,
)
from .embeddings import (
    EmbeddingRowPageV2,
    EmbeddingSetMaterializationV2,
    MaterializationPayloadV2,
)
from .lexical import LexicalProfileMaterializationV2


class ChunkEmbeddingMaterializationReaderV2(Protocol):
    def read_chunk_page(self, request: MaterializationRequestV2) -> ChunkMaterializationPageV2: ...

    def open_masked_text(self, request: MaterializationRequestV2) -> MaterializationPayloadV2: ...

    def resolve_embedding_set(
        self, request: MaterializationRequestV2
    ) -> EmbeddingSetMaterializationV2: ...

    def read_embedding_page(self, request: MaterializationRequestV2) -> EmbeddingRowPageV2: ...

    def open_dense_payload(self, request: MaterializationRequestV2) -> MaterializationPayloadV2: ...

    def read_lexical_profile(
        self, request: MaterializationRequestV2
    ) -> LexicalProfileMaterializationV2: ...


class MaterializationVerificationRequestV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.materialization-verification.v2"] = (
        "data-platform.l2.m07.materialization-verification.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    consumer_module: Literal["L3-M04"] = "L3-M04"
    organization_id: OrganizationId
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    expected_artifact_checksum: Sha256


class MaterializationVerificationResultV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.materialization-verification-result.v2"] = (
        "data-platform.l2.m07.materialization-verification-result.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    organization_id: OrganizationId
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    state: Literal["VERIFIED", "MISSING", "CONFLICT"]
    item_count: int = Field(ge=0)
    item_root: Sha256
    catalog_root: Sha256
    reference_root: Sha256


class MaterializationVerificationReaderV2(Protocol):
    def verify(
        self, request: MaterializationVerificationRequestV2
    ) -> MaterializationVerificationResultV2: ...


_OPERATIONS = {
    "read_chunk_page": "READ_CHUNK_PAGE",
    "open_masked_text": "OPEN_MASKED_TEXT",
    "resolve_embedding_set": "RESOLVE_EMBEDDING_SET",
    "read_embedding_page": "READ_EMBEDDING_PAGE",
    "open_dense_payload": "OPEN_DENSE_PAYLOAD",
    "read_lexical_profile": "READ_LEXICAL_PROFILE",
}


def default_materialization_policy(authorization: MaterializationAuthorizationV2, _: str) -> None:
    """Only the L3-M02 consumer, for the published-index purpose, may read V2 payloads."""
    if (
        authorization.consumer_module != MATERIALIZATION_CONSUMER
        or authorization.purpose != MATERIALIZATION_PURPOSE
    ):
        raise MaterializationReadError("L2-M07-MATERIALIZATION-FORBIDDEN")


class AuthorizedMaterializationReaderV2:
    """Authorize first, then verify that every response is bound to the exact request."""

    def __init__(
        self,
        *,
        loaders: dict[str, Callable[[MaterializationRequestV2], Any]],
        authorize: Callable[[MaterializationAuthorizationV2, str], None] = (
            default_materialization_policy
        ),
    ) -> None:
        self._loaders = loaders
        self._authorize = authorize

    def _read(self, method: str, request: MaterializationRequestV2) -> Any:
        operation = _OPERATIONS[method]
        if request.operation != operation:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        if request.organization_id != request.authorization.organization_id:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-TENANT-MISMATCH")
        try:
            self._authorize(request.authorization, operation)
        except MaterializationReadError:
            raise
        except Exception as error:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-FORBIDDEN") from error
        loader = self._loaders.get(operation)
        if loader is None:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-UNAVAILABLE")
        result = loader(request)
        if getattr(result, "organization_id", request.organization_id) != request.organization_id:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-TENANT-MISMATCH")
        return result

    def read_chunk_page(self, request: MaterializationRequestV2) -> ChunkMaterializationPageV2:
        page = cast(ChunkMaterializationPageV2, self._read("read_chunk_page", request))
        if (
            page.artifact_id,
            page.artifact_version,
            page.artifact_checksum,
            page.collection_root,
        ) != (
            request.artifact_id,
            request.artifact_version,
            request.expected_artifact_checksum,
            request.expected_collection_root,
        ):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        return page

    def open_masked_text(self, request: MaterializationRequestV2) -> MaterializationPayloadV2:
        payload = cast(MaterializationPayloadV2, self._read("open_masked_text", request))
        if payload.payload_kind != "MASKED_UTF8":
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        return payload

    def resolve_embedding_set(
        self, request: MaterializationRequestV2
    ) -> EmbeddingSetMaterializationV2:
        value = cast(EmbeddingSetMaterializationV2, self._read("resolve_embedding_set", request))
        if (
            value.embedding_set_id,
            value.artifact_version,
            value.artifact_checksum,
            value.collection_root,
        ) != (
            request.artifact_id,
            request.artifact_version,
            request.expected_artifact_checksum,
            request.expected_collection_root,
        ):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        if request.expected_profile_root and value.profile_root != request.expected_profile_root:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        return value

    def read_embedding_page(self, request: MaterializationRequestV2) -> EmbeddingRowPageV2:
        page = cast(EmbeddingRowPageV2, self._read("read_embedding_page", request))
        if (page.embedding_set_id, page.collection_root, page.profile_root) != (
            request.artifact_id,
            request.expected_collection_root,
            request.expected_profile_root,
        ) or any(item.profile_root != request.expected_profile_root for item in page.items):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        return page

    def open_dense_payload(self, request: MaterializationRequestV2) -> MaterializationPayloadV2:
        payload = cast(MaterializationPayloadV2, self._read("open_dense_payload", request))
        if payload.payload_kind != "DENSE_FLOAT32_LE":
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        return payload

    def read_lexical_profile(
        self, request: MaterializationRequestV2
    ) -> LexicalProfileMaterializationV2:
        profile = cast(LexicalProfileMaterializationV2, self._read("read_lexical_profile", request))
        if profile.profile_root != request.expected_profile_root:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")
        return profile


__all__ = [
    "AuthorizedMaterializationReaderV2",
    "ChunkEmbeddingMaterializationReaderV2",
    "MaterializationVerificationReaderV2",
    "MaterializationVerificationRequestV2",
    "MaterializationVerificationResultV2",
    "default_materialization_policy",
]
