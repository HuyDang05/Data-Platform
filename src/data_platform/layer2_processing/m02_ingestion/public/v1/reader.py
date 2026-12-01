"""Public committed raw-envelope batch reader."""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1

from .envelopes import (
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeCollectionReferenceV1,
    RawEnvelopeV1,
)


class RawEnvelopeBatchResolveRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M04"] = "L2-M04"
    artifact: ImmutableArtifactReferenceV1


class RawEnvelopeBatchReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M04"] = "L2-M04"
    artifact_id: UUID
    artifact_version: Literal[1] = 1
    artifact_checksum: Sha256
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    asset_id: str = Field(min_length=1, max_length=128)


class RawEnvelopeBatchV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    artifact_id: UUID
    checksum_sha256: Sha256
    envelopes: tuple[RawEnvelopeV1, ...] = Field(max_length=1000)


class RawEnvelopeCollectionResolveRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M04"] = "L2-M04"
    artifact: ImmutableArtifactReferenceV1


class RawEnvelopeCollectionPageRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M04"] = "L2-M04"
    root_reference_id: UUID
    root_checksum: Sha256
    cursor: str | None = None
    max_pages: int = Field(default=100, ge=1, le=500)


class RawEnvelopeCollectionPageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    root_reference_id: UUID
    root_checksum: Sha256
    pages: tuple[RawEnvelopeBatchReferenceV1, ...] = Field(max_length=500)
    next_cursor: str | None = None


class RawEnvelopeBatchReaderV1(Protocol):
    def read_batch(self, request: RawEnvelopeBatchReadRequestV1) -> RawEnvelopeBatchV1: ...


class RawEnvelopeBatchReferenceResolverV1(Protocol):
    def resolve_reference(
        self, request: RawEnvelopeBatchResolveRequestV1
    ) -> RawEnvelopeBatchReferenceV1: ...


class RawEnvelopeCollectionReaderV1(Protocol):
    def read_collection_page(
        self, request: RawEnvelopeCollectionPageRequestV1
    ) -> RawEnvelopeCollectionPageV1: ...


class RawEnvelopeCollectionReferenceResolverV1(Protocol):
    def resolve_collection_reference(
        self, request: RawEnvelopeCollectionResolveRequestV1
    ) -> RawEnvelopeCollectionReferenceV1: ...


__all__ = [
    "RawEnvelopeBatchReadRequestV1",
    "RawEnvelopeBatchReaderV1",
    "RawEnvelopeBatchReferenceResolverV1",
    "RawEnvelopeBatchResolveRequestV1",
    "RawEnvelopeBatchV1",
    "RawEnvelopeCollectionPageRequestV1",
    "RawEnvelopeCollectionPageV1",
    "RawEnvelopeCollectionReaderV1",
    "RawEnvelopeCollectionReferenceResolverV1",
    "RawEnvelopeCollectionResolveRequestV1",
]
