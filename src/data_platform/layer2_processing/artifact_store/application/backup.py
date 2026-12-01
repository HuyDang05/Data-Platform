"""Checksum manifest backup and an actual decrypt/read restore drill."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import Any

from data_platform.layer2_processing.artifact_store.application.service import (
    DurableArtifactService,
)
from data_platform.layer2_processing.artifact_store.infrastructure.db import SqlArtifactCatalog


class ArtifactBackupService:
    def __init__(self, catalog: SqlArtifactCatalog, artifacts: DurableArtifactService) -> None:
        self.catalog, self.artifacts = catalog, artifacts

    def create_manifest(self, organization_id: str, *, limit: int = 10_000) -> dict[str, Any]:
        rows = self.catalog.list(organization_id, limit=min(limit, 10_000))
        entries = [
            {
                "catalog_id": item.catalog_id,
                "artifact_id": str(item.artifact.artifact_id),
                "artifact_version": item.artifact.artifact_version,
                "plaintext_checksum": item.plaintext_checksum,
                "ciphertext_checksum": item.encryption.ciphertext_checksum,
                "key_version": item.encryption.key_version,
            }
            for item in sorted(rows, key=lambda value: value.catalog_id)
        ]
        body = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
        checksum = sha256(body).hexdigest()
        backup_id = sha256(f"L2-W4-BACKUP\n{organization_id}\n{checksum}".encode()).hexdigest()
        self.catalog.record_backup(organization_id, backup_id, checksum, len(entries), body)
        return {
            "backup_id": backup_id,
            "manifest_checksum": checksum,
            "artifact_count": len(entries),
        }

    def restore_drill(self, organization_id: str, backup_id: str) -> dict[str, Any]:
        verified = 0
        for item in self.catalog.list(organization_id, limit=10_000):
            content = self.artifacts.open(organization_id, item.catalog_id).read()
            if sha256(content).hexdigest() != item.plaintext_checksum:
                raise ValueError("L2-RESTORE-DRILL-CHECKSUM-MISMATCH")
            verified += 1
        self.catalog.verify_backup(organization_id, backup_id)
        return {"backup_id": backup_id, "verified_artifacts": verified, "state": "VERIFIED"}


__all__ = ["ArtifactBackupService"]
