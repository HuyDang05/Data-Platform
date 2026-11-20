from dataclasses import dataclass

from data_platform.layer2.quality_review.public.v1.events import normalize_manifest_event_type

from ...public.v1.intake import ManifestIntakeRequestV1


@dataclass(frozen=True, slots=True)
class ManifestEventReference:
    event_id: str
    event_type: str
    organization_id: str
    correlation_id: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str


def to_intake(event: ManifestEventReference) -> ManifestIntakeRequestV1:
    canonical = normalize_manifest_event_type(event.event_type)
    if canonical != "layer2.artifact-manifest.published.v1":
        raise ValueError("UNSUPPORTED_MANIFEST_EVENT")
    return ManifestIntakeRequestV1(
        organization_id=event.organization_id,
        correlation_id=event.correlation_id,
        trigger="EVENT",
        event_id=event.event_id,
        manifest_id=event.manifest_id,
        manifest_version=event.manifest_version,
        manifest_checksum=event.manifest_checksum,
        idempotency_key=f"{event.organization_id}:{event.manifest_id}:{event.manifest_version}:{event.manifest_checksum}",
    )


__all__ = ["ManifestEventReference", "to_intake"]
