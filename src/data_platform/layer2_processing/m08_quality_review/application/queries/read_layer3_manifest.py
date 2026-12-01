"""Project the actual M08 manifest domain through the successor public contract."""

from typing import Literal, Protocol, cast

from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    PublishedArtifactEntryV2,
    PublishedArtifactGroupV2,
    PublishedManifestOmissionV2,
    PublishedManifestReadRequestV2,
    PublishedManifestV2,
)


class ManifestLookup(Protocol):
    def get_manifest(
        self, organization_id: str, manifest_id: str, version: int
    ) -> ArtifactManifest | None: ...


class ReadLayer3Manifest:
    def __init__(self, lookup: ManifestLookup) -> None:
        self._lookup = lookup

    def read(self, request: PublishedManifestReadRequestV2) -> PublishedManifestV2:
        manifest = self._lookup.get_manifest(
            request.organization_id, request.manifest_id, request.manifest_version
        )
        if manifest is None:
            raise ValueError("L2-M08-MANIFEST-NOT-FOUND")
        if manifest.organization_id != request.organization_id:
            raise ValueError("L2-M08-ORGANIZATION-MISMATCH")
        if manifest.version != request.manifest_version:
            raise ValueError("L2-M08-MANIFEST-VERSION-MISMATCH")
        if manifest.content_checksum != request.expected_content_checksum:
            raise ValueError("L2-M08-MANIFEST-CHECKSUM-MISMATCH")
        if manifest.lifecycle not in {
            ManifestLifecycle.PUBLISHED,
            ManifestLifecycle.SUPERSEDED,
            ManifestLifecycle.REVOKED,
        }:
            raise ValueError("L2-M08-MANIFEST-NOT-PUBLISHED")
        return PublishedManifestV2(
            manifest_id=manifest.manifest_id,
            logical_id=manifest.logical_id,
            version=manifest.version,
            organization_id=manifest.organization_id,
            root_run_id=manifest.root_run_id,
            generation=manifest.generation,
            scope_key=manifest.scope_key,
            quality_report_id=manifest.quality_report_id,
            lineage_root=manifest.lineage_root,
            completeness=cast(Literal["COMPLETE", "PARTIAL"], manifest.completeness),
            groups=tuple(
                PublishedArtifactGroupV2(
                    kind=group.kind,
                    required=group.required,
                    applicable=group.applicable,
                    applicability_proof=group.applicability_proof,
                    entries=tuple(
                        PublishedArtifactEntryV2(
                            logical_id=entry.logical_id,
                            artifact_id=entry.artifact_id,
                            version=entry.version,
                            group_kind=entry.group_kind,
                            checksum=entry.checksum,
                            size_bytes=entry.size_bytes,
                            producer_module=entry.producer_module,
                            accepted=entry.accepted,
                            retention_class=entry.retention_class,
                            evidence_reference_ids=entry.evidence_reference_ids,
                            source_reference_ids=entry.source_reference_ids,
                        )
                        for entry in group.entries
                    ),
                )
                for group in manifest.groups
            ),
            omissions=tuple(
                PublishedManifestOmissionV2(
                    group_kind=item.group_kind,
                    target_id=item.target_id,
                    reason_code=item.reason_code,
                    omitted_count=item.omitted_count,
                    omitted_root=item.omitted_root,
                )
                for item in manifest.omissions
            ),
            content_checksum=manifest.content_checksum,
            lifecycle=_PUBLIC_LIFECYCLE[manifest.lifecycle],
        )


_PUBLIC_LIFECYCLE: dict[ManifestLifecycle, Literal["PUBLISHED", "SUPERSEDED", "REVOKED"]] = {
    ManifestLifecycle.PUBLISHED: "PUBLISHED",
    ManifestLifecycle.SUPERSEDED: "SUPERSEDED",
    ManifestLifecycle.REVOKED: "REVOKED",
}


__all__ = ["ManifestLookup", "ReadLayer3Manifest"]
