from data_platform.layer2.quality_review.domain.manifests import ArtifactManifest


class InMemoryPublicationRepository:
    def __init__(self) -> None:
        self.manifests: dict[tuple[str, str], ArtifactManifest] = {}

    def save_manifest(self, manifest: ArtifactManifest) -> None:
        self.manifests[(manifest.organization_id, manifest.manifest_id)] = manifest

    def get_manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifest | None:
        return self.manifests.get((organization_id, manifest_id))


__all__ = ["InMemoryPublicationRepository"]
