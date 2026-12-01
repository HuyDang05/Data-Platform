"""Bounded reconciliation, retention and reference-only operational projections."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any

from data_platform.layer2_processing.artifact_store.application.service import (
    DurableArtifactService,
)
from data_platform.layer2_processing.artifact_store.infrastructure.db import SqlArtifactCatalog
from data_platform.layer2_processing.artifact_store.infrastructure.storage import ObjectStore
from data_platform.layer2_processing.contracts.v2 import ArtifactLifecycleState


class ArtifactOperations:
    def __init__(
        self, service: DurableArtifactService, catalog: SqlArtifactCatalog, objects: ObjectStore
    ) -> None:
        self.service, self.catalog, self.objects = service, catalog, objects

    def reconcile(
        self, organization_id: str, *, dry_run: bool = True, limit: int = 200
    ) -> tuple[dict[str, Any], ...]:
        anomalies: list[dict[str, Any]] = []
        references = self.catalog.list(organization_id, limit=min(limit, 200))
        expected_keys: set[str] = set()
        for reference in references:
            key = self.service._object_key(organization_id, reference.catalog_id)
            expected_keys.add(key)
            head = self.objects.head(key)
            code = None
            if reference.lifecycle_state != ArtifactLifecycleState.DELETED and head is None:
                code = "MISSING_OBJECT"
            elif head is not None:
                actual_checksum = sha256(self.objects.get(key)).hexdigest()
                if actual_checksum != reference.encryption.ciphertext_checksum:
                    code = "CIPHERTEXT_CHECKSUM_MISMATCH"
            if code is None and (
                reference.lifecycle_state == ArtifactLifecycleState.WAITING_PUBLICATION
                and reference.committed_at
                and reference.committed_at < datetime.now(UTC) - timedelta(minutes=15)
            ):
                code = "STUCK_PUBLICATION"
            if code:
                anomaly_id = sha256(
                    f"{organization_id}:{reference.catalog_id}:{code}".encode()
                ).hexdigest()
                item = {"anomaly_id": anomaly_id, "catalog_id": reference.catalog_id, "code": code}
                anomalies.append(item)
                if not dry_run:
                    self.catalog.record_anomaly(
                        organization_id, anomaly_id, reference.catalog_id, code, code
                    )
        tenant = sha256(organization_id.encode()).hexdigest()
        for object_metadata in self.objects.list(f"layer2/{tenant}/objects/", min(limit, 200)):
            if object_metadata.key not in expected_keys:
                anomaly_id = sha256(
                    f"{organization_id}:{object_metadata.key}:ORPHAN_OBJECT".encode()
                ).hexdigest()
                anomaly = {"anomaly_id": anomaly_id, "catalog_id": None, "code": "ORPHAN_OBJECT"}
                anomalies.append(anomaly)
                if not dry_run:
                    self.catalog.record_anomaly(
                        organization_id, anomaly_id, None, "ORPHAN_OBJECT", "unreferenced object"
                    )
        return tuple(anomalies)

    def retention_candidates(
        self, organization_id: str, *, now: datetime, limit: int = 200
    ) -> tuple[str, ...]:
        windows = {
            "TRANSIENT": timedelta(days=7),
            "STANDARD": timedelta(days=90),
            "EVIDENCE": timedelta(days=365),
        }
        return tuple(
            item.catalog_id
            for item in self.catalog.list(organization_id, limit=min(limit, 200))
            if item.retention_class in windows
            and item.lifecycle_state
            in {ArtifactLifecycleState.COMMITTED, ArtifactLifecycleState.WAITING_PUBLICATION}
            and item.created_at + windows[item.retention_class] <= now
        )

    def snapshot(self, organization_id: str, profile: str) -> dict[str, Any]:
        values = self.catalog.operations_snapshot(organization_id)
        return {
            "environment_profile": profile,
            "database_readiness": "READY",
            "artifact_store_readiness": "READY",
            "encryption": {
                "mode": "AES_256_GCM_ENVELOPE",
                "key_version": self.service.cipher.key_version,
            },
            "m05_index_status": "PERSISTENT_REQUIRED",
            "worker_recovery_status": "REGISTERED",
            "contract_status": "CANDIDATE",
            "layer3_handoff_status": "BLOCKED_INCOMPLETE_LAYER2",
            "final_publication_blockers": ("L2-M06", "L2-M07", "L2-M08"),
            "live_atlas_e2e": "PENDING",
            "live_drive_e2e": "PENDING",
            **values,
        }


__all__ = ["ArtifactOperations"]
