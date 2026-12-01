from datetime import datetime

from data_platform.layer2_processing.m08_quality_review.domain.canonicalization import (
    publication_key,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.domain.publication import PublicationIntent


def prepare(
    manifest: ArtifactManifest, deadline_at: datetime
) -> tuple[ArtifactManifest, PublicationIntent]:
    key = publication_key(
        manifest.organization_id, manifest.scope_key, manifest.version, manifest.content_checksum
    )
    return manifest.transition(ManifestLifecycle.COMMITTING), PublicationIntent(
        key, manifest.manifest_id, manifest.content_checksum, 0, deadline_at
    )


__all__ = ["prepare"]
