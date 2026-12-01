"""Capability-gated durable publication composition."""

from dataclasses import dataclass

from data_platform.layer2_processing.artifact_store.application import (
    ArtifactBackupService,
    ArtifactOperations,
    DurableArtifactService,
)
from data_platform.layer2_processing.artifact_store.infrastructure.db import SqlArtifactCatalog
from data_platform.layer2_processing.artifact_store.infrastructure.encryption import EnvelopeCipher
from data_platform.layer2_processing.artifact_store.infrastructure.storage import (
    ObjectStore,
    S3CompatibleObjectStore,
)


@dataclass(frozen=True, slots=True)
class PublicationRuntime:
    artifacts: DurableArtifactService
    operations: ArtifactOperations
    backups: ArtifactBackupService
    catalog: SqlArtifactCatalog
    production_like: bool


def build_publication_runtime(
    *,
    profile: str,
    catalog: SqlArtifactCatalog,
    object_store: ObjectStore,
    master_key: bytes,
    key_version: str,
) -> PublicationRuntime:
    production_like = profile in {"production", "production_like"}
    if production_like and not isinstance(object_store, S3CompatibleObjectStore):
        raise ValueError("production-like publication requires an S3-compatible object store")
    cipher = EnvelopeCipher(master_key, key_version)
    artifacts = DurableArtifactService(catalog, object_store, cipher)
    return PublicationRuntime(
        artifacts=artifacts,
        operations=ArtifactOperations(artifacts, catalog, object_store),
        backups=ArtifactBackupService(catalog, artifacts),
        catalog=catalog,
        production_like=production_like,
    )


__all__ = ["PublicationRuntime", "build_publication_runtime"]
