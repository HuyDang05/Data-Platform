from data_platform.layer2.quality_review.domain.manifests import ArtifactManifest, ManifestLifecycle
from data_platform.layer2.quality_review.domain.revocation import Revocation


def revoke(manifest: ArtifactManifest, command: Revocation) -> ArtifactManifest:
    if command.manifest_id != manifest.manifest_id or command.expected_version != manifest.version:
        raise ValueError("revoke target mismatch")
    return manifest.transition(ManifestLifecycle.REVOKED)


__all__ = ["revoke"]
