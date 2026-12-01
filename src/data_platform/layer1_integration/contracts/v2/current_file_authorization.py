"""Layer 1 owner authorization contract for immutable file reads."""

from typing import Protocol

from data_platform.layer1_integration.contracts.v1 import ConnectorReadReferenceV1

from .file_asset_read import FileAssetReadRequestV2, PublishedFileSnapshotV2


class CurrentPublishedFileAuthorizationV2(Protocol):
    def __call__(
        self, request: FileAssetReadRequestV2
    ) -> tuple[ConnectorReadReferenceV1, PublishedFileSnapshotV2]: ...


__all__ = ["CurrentPublishedFileAuthorizationV2"]
