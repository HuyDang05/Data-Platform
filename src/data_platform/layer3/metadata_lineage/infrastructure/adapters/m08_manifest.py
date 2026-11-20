from data_platform.layer2.quality_review.public.v2 import (
    PublishedManifestReaderV2,
    PublishedManifestReadRequestV2,
)

from ...domain.manifests import ManifestEntry, ManifestIdentity, ManifestSnapshot, Omission


class M08ManifestAdapter:
    def __init__(self, reader: PublishedManifestReaderV2) -> None:
        self._reader = reader

    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        value = self._reader.read(
            PublishedManifestReadRequestV2(
                organization_id=organization_id,
                manifest_id=manifest_id,
                manifest_version=version,
                expected_content_checksum=checksum,
            )
        )
        if (value.organization_id, value.manifest_id, value.version, value.content_checksum) != (
            organization_id,
            manifest_id,
            version,
            checksum,
        ):
            raise ValueError("M08_MANIFEST_BINDING_MISMATCH")
        entries = tuple(
            ManifestEntry(
                item.artifact_id,
                item.version,
                item.group_kind,
                item.checksum,
                item.accepted,
                group.applicable,
            )
            for group in value.groups
            for item in group.entries
        )
        omissions = tuple(
            Omission(
                item.group_kind,
                item.target_id,
                item.reason_code,
                item.omitted_count,
                item.omitted_root,
            )
            for item in value.omissions
        )
        return ManifestSnapshot(
            ManifestIdentity(
                value.organization_id,
                value.scope_key,
                value.manifest_id,
                value.version,
                value.content_checksum,
            ),
            value.root_run_id,
            value.generation,
            value.lifecycle,
            value.completeness,
            value.quality_report_id,
            value.lineage_root,
            entries,
            omissions,
        )


__all__ = ["M08ManifestAdapter"]
