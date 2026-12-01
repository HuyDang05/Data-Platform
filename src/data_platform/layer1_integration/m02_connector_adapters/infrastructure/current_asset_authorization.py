"""Layer 1-owned current authorization lookup for structured business reads."""

from collections.abc import Callable
from datetime import datetime

from data_platform.layer1_integration.contracts.v1 import (
    AssetReadDenied,
    AssetReadRequestV1,
    ConnectorReadReferenceV1,
    PublishedAssetV1,
    StructuredAssetReadRequestV2,
    authorize_asset_read,
)
from data_platform.layer1_integration.contracts.v2 import (
    FileAssetReadRequestV2,
    PublishedFileSnapshotV2,
)


class CurrentPublishedAssetAuthorization:
    """Resolve current owner state and reject stale caller copies fail closed."""

    def __init__(
        self,
        lookup: Callable[
            [str, object, object], tuple[ConnectorReadReferenceV1, PublishedAssetV1] | None
        ],
        clock: Callable[[], datetime],
    ) -> None:
        self._lookup = lookup
        self._clock = clock

    def __call__(
        self, request: StructuredAssetReadRequestV2
    ) -> tuple[ConnectorReadReferenceV1, PublishedAssetV1]:
        current = self._lookup(request.organization_id, request.reference_id, request.asset_id)
        if current is None:
            raise AssetReadDenied("L1-ASSET-REFERENCE-INACTIVE")
        reference, asset = current
        compatibility = AssetReadRequestV1(
            organization_id=request.organization_id,
            source_id=request.source_id,
            config_version_id=request.config_version_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            reference_id=request.reference_id,
            asset_id=request.asset_id,
            adapter_pin=request.adapter_pin,
        )
        authorize_asset_read(compatibility, reference, asset, now=self._clock())
        return reference, asset


class CurrentPublishedFileAuthorization:
    """Resolve current publication plus immutable provider evidence for every v2 call."""

    def __init__(
        self,
        lookup: Callable[
            [str, object, object],
            tuple[ConnectorReadReferenceV1, PublishedAssetV1, PublishedFileSnapshotV2] | None,
        ],
        clock: Callable[[], datetime],
    ) -> None:
        self._lookup = lookup
        self._clock = clock

    def __call__(
        self, request: FileAssetReadRequestV2
    ) -> tuple[ConnectorReadReferenceV1, PublishedFileSnapshotV2]:
        current = self._lookup(request.organization_id, request.reference_id, request.asset_id)
        if current is None:
            raise AssetReadDenied("L1-ASSET-REFERENCE-INACTIVE")
        reference, asset, snapshot = current
        compatibility = AssetReadRequestV1(
            organization_id=request.organization_id,
            source_id=request.source_id,
            config_version_id=request.config_version_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            reference_id=request.reference_id,
            asset_id=request.asset_id,
            adapter_pin=request.adapter_pin,
        )
        authorize_asset_read(compatibility, reference, asset, now=self._clock())
        expected = (
            request.organization_id,
            request.source_id,
            request.config_version_id,
            request.manifest_id,
            request.manifest_version,
            request.reference_id,
            request.asset_id,
            request.adapter_pin,
        )
        observed = (
            snapshot.organization_id,
            snapshot.source_id,
            snapshot.config_version_id,
            snapshot.manifest_id,
            snapshot.manifest_version,
            snapshot.reference_id,
            snapshot.asset_id,
            snapshot.adapter_pin,
        )
        if expected != observed:
            raise AssetReadDenied("L1-ASSET-PROVIDER-BINDING-MISMATCH")
        return reference, snapshot


__all__ = ["CurrentPublishedAssetAuthorization", "CurrentPublishedFileAuthorization"]
