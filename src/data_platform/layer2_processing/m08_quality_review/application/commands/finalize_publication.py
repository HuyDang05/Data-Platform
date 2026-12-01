from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import (
    ManifestHead,
    publish_allowed,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)


def finalize(
    manifest: ArtifactManifest,
    head: ManifestHead,
    *,
    expected_head_revision: int,
    active_generation: int,
    cancelled: bool,
) -> tuple[ArtifactManifest, ManifestHead]:
    publish_allowed(active_generation, manifest.generation, cancelled)
    return manifest.transition(ManifestLifecycle.PUBLISHED), head.advance(
        manifest.manifest_id, expected_head_revision
    )


__all__ = ["finalize"]
