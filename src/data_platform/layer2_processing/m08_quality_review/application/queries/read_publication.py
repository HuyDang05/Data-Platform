from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.domain.revocation import Revocation


def serving_eligible(manifest: ArtifactManifest, revocation: Revocation | None = None) -> bool:
    return manifest.lifecycle == ManifestLifecycle.PUBLISHED and revocation is None


__all__ = ["serving_eligible"]
