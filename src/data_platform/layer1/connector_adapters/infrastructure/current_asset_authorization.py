"""Layer 1-owned current authorization lookup for structured business reads."""

from collections.abc import Callable
from datetime import datetime

from data_platform.layer1.contracts.v1 import (
    AssetReadDenied,
    AssetReadRequestV1,
    ConnectorReadReferenceV1,
    PublishedAssetV1,
    StructuredAssetReadRequestV2,
    authorize_asset_read,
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
        current = self._lookup(
            request.organization_id, request.reference_id, request.asset_id
        )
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


__all__ = ["CurrentPublishedAssetAuthorization"]
