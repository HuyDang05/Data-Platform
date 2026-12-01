"""Fail-closed validation of the single canonical Layer 1 intake event."""

from datetime import datetime

from data_platform.layer1_integration.contracts.v1 import (
    EventEnvelopeV1,
    ManifestPublishedPayloadV1,
)

from .errors import QuarantineError

SUPPORTED_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)


def validate_manifest_event(event: EventEnvelopeV1, *, now: datetime) -> ManifestPublishedPayloadV1:
    if event.event_type != "layer1.source-manifest.published.v1" or event.event_version != "1.0":
        raise QuarantineError("L2-M01-UNSUPPORTED-CONTRACT")
    if not isinstance(event.payload, ManifestPublishedPayloadV1):
        raise QuarantineError("L2-M01-UNSUPPORTED-PAYLOAD")
    payload = event.payload
    manifest = payload.manifest
    reference = payload.read_reference
    if event.organization_id != manifest.organization_id:
        raise QuarantineError("L2-M01-BINDING-MISMATCH")
    if (
        event.aggregate_id != manifest.manifest_id
        or event.aggregate_version != manifest.manifest_version
    ):
        raise QuarantineError("L2-M01-AGGREGATE-MISMATCH")
    if reference.status != "ACTIVE" or now >= reference.expires_at:
        raise QuarantineError("L2-M01-REFERENCE-INACTIVE")
    if "READ_PUBLISHED_ASSET" not in reference.capabilities:
        raise QuarantineError("L2-M01-REFERENCE-CAPABILITY")
    seen: set[str] = set()
    for asset in payload.published_assets:
        if asset.asset_id in seen:
            raise QuarantineError("L2-M01-DUPLICATE-ASSET")
        seen.add(asset.asset_id)
        if asset.eligibility_decision != "ELIGIBLE":
            raise QuarantineError("L2-M01-ASSET-INELIGIBLE")
        if asset.data_kind == "MONGODB_DOCUMENTS":
            if asset.mime_type is not None:
                raise QuarantineError("L2-M01-UNSUPPORTED-MIME")
        elif asset.data_kind == "FILE_BYTES":
            if asset.mime_type not in SUPPORTED_MIME_TYPES:
                raise QuarantineError("L2-M01-UNSUPPORTED-MIME")
        else:
            raise QuarantineError("L2-M01-UNSUPPORTED-DATA-KIND")
    return payload


__all__ = ["SUPPORTED_MIME_TYPES", "validate_manifest_event"]
