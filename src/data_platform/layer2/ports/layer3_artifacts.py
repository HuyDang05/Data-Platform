"""Replaceable Layer 3 artifact boundary used by Layer 2 modules."""

from typing import Protocol

from data_platform.layer2.contracts.v1 import (
    ArtifactReceiptV1,
    CommitArtifactRequestV1,
    StageArtifactRequestV1,
)


class Layer3ArtifactPortV1(Protocol):
    def stage(self, request: StageArtifactRequestV1, content: bytes) -> ArtifactReceiptV1: ...

    def commit(self, request: CommitArtifactRequestV1) -> ArtifactReceiptV1: ...


__all__ = ["Layer3ArtifactPortV1"]
