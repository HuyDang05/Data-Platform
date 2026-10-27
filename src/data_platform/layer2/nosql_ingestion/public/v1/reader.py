"""Public committed raw-envelope batch reader."""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract

from .envelopes import RawEnvelopeV1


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


class RawEnvelopeBatchReaderV1(Protocol):
    def read_batch(self, request: RawEnvelopeBatchReadRequestV1) -> RawEnvelopeBatchV1: ...


__all__ = ["RawEnvelopeBatchReadRequestV1", "RawEnvelopeBatchReaderV1", "RawEnvelopeBatchV1"]
