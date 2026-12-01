"""Transactional artifact catalog, outbox, acknowledgement and anomaly repository."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_platform.layer2_processing.contracts.v2 import (
    ArtifactCatalogReferenceV2,
    Layer3HandoffV2,
    PublicationAcknowledgementV2,
)

from .models import (
    ARTIFACT_CATALOG,
    BACKUP_MANIFESTS,
    OPERATION_AUDIT,
    PUBLICATION_ACKNOWLEDGEMENTS,
    PUBLICATION_OUTBOX,
    RECONCILIATION_ANOMALIES,
)


class SqlArtifactCatalog:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._sessions = session_factory

    def get(self, organization_id: str, catalog_id: str) -> ArtifactCatalogReferenceV2 | None:
        with self._sessions() as session:
            payload = session.execute(
                select(ARTIFACT_CATALOG.c.safe_metadata).where(
                    ARTIFACT_CATALOG.c.organization_id == organization_id,
                    ARTIFACT_CATALOG.c.catalog_id == catalog_id,
                )
            ).scalar_one_or_none()
        return None if payload is None else ArtifactCatalogReferenceV2.model_validate_json(payload)

    def get_by_idempotency(
        self, organization_id: str, idempotency_key: str
    ) -> ArtifactCatalogReferenceV2 | None:
        with self._sessions() as session:
            payload = session.execute(
                select(ARTIFACT_CATALOG.c.safe_metadata).where(
                    ARTIFACT_CATALOG.c.organization_id == organization_id,
                    ARTIFACT_CATALOG.c.idempotency_key == idempotency_key,
                )
            ).scalar_one_or_none()
        return None if payload is None else ArtifactCatalogReferenceV2.model_validate_json(payload)

    def insert_staged(self, reference: ArtifactCatalogReferenceV2) -> None:
        values = self._values(reference)
        with self._sessions() as session:
            try:
                session.execute(insert(ARTIFACT_CATALOG).values(**values))
                session.commit()
            except IntegrityError as error:
                session.rollback()
                existing = self.get_by_idempotency(
                    reference.organization_id, reference.idempotency_key
                )
                if existing is None or existing.plaintext_checksum != reference.plaintext_checksum:
                    raise ValueError("L2-ARTIFACT-IDEMPOTENCY-CONFLICT") from error

    def replace(self, reference: ArtifactCatalogReferenceV2, expected_revision: int) -> None:
        values = self._values(reference)
        with self._sessions() as session:
            result = session.execute(
                update(ARTIFACT_CATALOG)
                .where(
                    ARTIFACT_CATALOG.c.organization_id == reference.organization_id,
                    ARTIFACT_CATALOG.c.catalog_id == reference.catalog_id,
                    ARTIFACT_CATALOG.c.revision == expected_revision,
                )
                .values(**values)
            )
            if getattr(result, "rowcount", 0) != 1:
                raise ValueError("L2-ARTIFACT-CATALOG-CAS-CONFLICT")
            session.commit()

    def commit_with_outbox(
        self, reference: ArtifactCatalogReferenceV2, handoff: Layer3HandoffV2
    ) -> None:
        event_id = handoff.handoff_id
        with self._sessions() as session:
            row = session.execute(
                select(ARTIFACT_CATALOG.c.revision)
                .where(
                    ARTIFACT_CATALOG.c.organization_id == reference.organization_id,
                    ARTIFACT_CATALOG.c.catalog_id == reference.catalog_id,
                )
                .with_for_update()
            ).scalar_one()
            if row != reference.revision - 1:
                raise ValueError("L2-ARTIFACT-CATALOG-CAS-CONFLICT")
            session.execute(
                update(ARTIFACT_CATALOG)
                .where(
                    ARTIFACT_CATALOG.c.organization_id == reference.organization_id,
                    ARTIFACT_CATALOG.c.catalog_id == reference.catalog_id,
                )
                .values(**self._values(reference))
            )
            exists = session.execute(
                select(PUBLICATION_OUTBOX.c.event_id).where(
                    PUBLICATION_OUTBOX.c.organization_id == reference.organization_id,
                    PUBLICATION_OUTBOX.c.event_id == event_id,
                )
            ).scalar_one_or_none()
            if exists is None:
                session.execute(
                    insert(PUBLICATION_OUTBOX).values(
                        organization_id=reference.organization_id,
                        event_id=event_id,
                        catalog_id=reference.catalog_id,
                        handoff_id=handoff.handoff_id,
                        contract_version=handoff.contract_version,
                        safe_payload=handoff.model_dump_json().encode(),
                        state="PENDING",
                        attempts=0,
                        next_attempt_at=datetime.now(UTC),
                        created_at=datetime.now(UTC),
                    )
                )
            session.commit()

    def pending_outbox(self, organization_id: str, limit: int = 100) -> tuple[Layer3HandoffV2, ...]:
        with self._sessions() as session:
            payloads = session.scalars(
                select(PUBLICATION_OUTBOX.c.safe_payload)
                .where(
                    PUBLICATION_OUTBOX.c.organization_id == organization_id,
                    PUBLICATION_OUTBOX.c.state == "PENDING",
                    PUBLICATION_OUTBOX.c.next_attempt_at <= datetime.now(UTC),
                )
                .order_by(PUBLICATION_OUTBOX.c.created_at)
                .limit(min(limit, 100))
            )
            return tuple(Layer3HandoffV2.model_validate_json(item) for item in payloads)

    def mark_dispatched(self, organization_id: str, handoff_id: str) -> None:
        with self._sessions() as session:
            session.execute(
                update(PUBLICATION_OUTBOX)
                .where(
                    PUBLICATION_OUTBOX.c.organization_id == organization_id,
                    PUBLICATION_OUTBOX.c.handoff_id == handoff_id,
                )
                .values(state="DISPATCHED", attempts=PUBLICATION_OUTBOX.c.attempts + 1)
            )
            session.commit()

    def acknowledge(self, acknowledgement: PublicationAcknowledgementV2) -> None:
        with self._sessions() as session:
            existing = session.execute(
                select(PUBLICATION_ACKNOWLEDGEMENTS.c.acknowledgement_id).where(
                    PUBLICATION_ACKNOWLEDGEMENTS.c.organization_id
                    == acknowledgement.organization_id,
                    PUBLICATION_ACKNOWLEDGEMENTS.c.handoff_id == acknowledgement.handoff_id,
                    PUBLICATION_ACKNOWLEDGEMENTS.c.consumer_id == acknowledgement.consumer_id,
                )
            ).scalar_one_or_none()
            if existing is None:
                session.execute(
                    insert(PUBLICATION_ACKNOWLEDGEMENTS).values(
                        **acknowledgement.model_dump(exclude={"schema_version"})
                    )
                )
            session.execute(
                update(PUBLICATION_OUTBOX)
                .where(
                    PUBLICATION_OUTBOX.c.organization_id == acknowledgement.organization_id,
                    PUBLICATION_OUTBOX.c.handoff_id == acknowledgement.handoff_id,
                )
                .values(
                    state="ACKNOWLEDGED" if acknowledgement.accepted else "FAILED",
                    acknowledged_at=acknowledgement.acknowledged_at,
                )
            )
            session.commit()

    def list(
        self, organization_id: str, limit: int = 200
    ) -> tuple[ArtifactCatalogReferenceV2, ...]:
        with self._sessions() as session:
            payloads = session.scalars(
                select(ARTIFACT_CATALOG.c.safe_metadata)
                .where(ARTIFACT_CATALOG.c.organization_id == organization_id)
                .order_by(ARTIFACT_CATALOG.c.created_at.desc())
                .limit(min(limit, 200))
            )
            return tuple(ArtifactCatalogReferenceV2.model_validate_json(item) for item in payloads)

    def record_anomaly(
        self, organization_id: str, anomaly_id: str, catalog_id: str | None, code: str, detail: str
    ) -> None:
        with self._sessions() as session:
            exists = session.execute(
                select(RECONCILIATION_ANOMALIES.c.anomaly_id).where(
                    RECONCILIATION_ANOMALIES.c.organization_id == organization_id,
                    RECONCILIATION_ANOMALIES.c.anomaly_id == anomaly_id,
                )
            ).scalar_one_or_none()
            if exists is None:
                session.execute(
                    insert(RECONCILIATION_ANOMALIES).values(
                        organization_id=organization_id,
                        anomaly_id=anomaly_id,
                        catalog_id=catalog_id,
                        anomaly_code=code,
                        state="OPEN",
                        safe_detail=detail[:512],
                        detected_at=datetime.now(UTC),
                    )
                )
                session.commit()

    def operations_snapshot(self, organization_id: str) -> dict[str, Any]:
        with self._sessions() as session:
            artifacts = (
                session.execute(
                    select(ARTIFACT_CATALOG.c.lifecycle_state).where(
                        ARTIFACT_CATALOG.c.organization_id == organization_id
                    )
                )
                .scalars()
                .all()
            )
            outbox = (
                session.execute(
                    select(PUBLICATION_OUTBOX.c.state).where(
                        PUBLICATION_OUTBOX.c.organization_id == organization_id
                    )
                )
                .scalars()
                .all()
            )
            oldest_pending = session.execute(
                select(func.min(PUBLICATION_OUTBOX.c.created_at)).where(
                    PUBLICATION_OUTBOX.c.organization_id == organization_id,
                    PUBLICATION_OUTBOX.c.state.in_(("PENDING", "DISPATCHED")),
                )
            ).scalar_one_or_none()
            anomalies = (
                session.execute(
                    select(RECONCILIATION_ANOMALIES.c.anomaly_code).where(
                        RECONCILIATION_ANOMALIES.c.organization_id == organization_id,
                        RECONCILIATION_ANOMALIES.c.state == "OPEN",
                    )
                )
                .scalars()
                .all()
            )
        return {
            "artifact_lifecycle_counts": {
                state: artifacts.count(state) for state in sorted(set(artifacts))
            },
            "outbox_depth": sum(state in {"PENDING", "DISPATCHED"} for state in outbox),
            "oldest_pending_publication": oldest_pending,
            "quarantined_artifacts": artifacts.count("QUARANTINED"),
            "reconciliation_anomalies": tuple(sorted(anomalies)),
        }

    def record_backup(
        self,
        organization_id: str,
        backup_id: str,
        manifest_checksum: str,
        artifact_count: int,
        safe_manifest: bytes,
    ) -> None:
        with self._sessions() as session:
            exists = session.execute(
                select(BACKUP_MANIFESTS.c.backup_id).where(
                    BACKUP_MANIFESTS.c.organization_id == organization_id,
                    BACKUP_MANIFESTS.c.backup_id == backup_id,
                )
            ).scalar_one_or_none()
            if exists is None:
                session.execute(
                    insert(BACKUP_MANIFESTS).values(
                        organization_id=organization_id,
                        backup_id=backup_id,
                        manifest_checksum=manifest_checksum,
                        artifact_count=artifact_count,
                        safe_manifest=safe_manifest,
                        state="CREATED",
                        created_at=datetime.now(UTC),
                    )
                )
                session.commit()

    def verify_backup(self, organization_id: str, backup_id: str) -> None:
        with self._sessions() as session:
            result = session.execute(
                update(BACKUP_MANIFESTS)
                .where(
                    BACKUP_MANIFESTS.c.organization_id == organization_id,
                    BACKUP_MANIFESTS.c.backup_id == backup_id,
                )
                .values(state="VERIFIED", verified_at=datetime.now(UTC))
            )
            if getattr(result, "rowcount", 0) != 1:
                raise ValueError("L2-BACKUP-MANIFEST-NOT-FOUND")
            session.commit()

    def latest_backup(self, organization_id: str) -> dict[str, Any] | None:
        with self._sessions() as session:
            row = (
                session.execute(
                    select(
                        BACKUP_MANIFESTS.c.backup_id,
                        BACKUP_MANIFESTS.c.manifest_checksum,
                        BACKUP_MANIFESTS.c.artifact_count,
                        BACKUP_MANIFESTS.c.state,
                        BACKUP_MANIFESTS.c.created_at,
                        BACKUP_MANIFESTS.c.verified_at,
                    )
                    .where(BACKUP_MANIFESTS.c.organization_id == organization_id)
                    .order_by(BACKUP_MANIFESTS.c.created_at.desc())
                    .limit(1)
                )
                .mappings()
                .one_or_none()
            )
        return None if row is None else dict(row)

    def record_operation(
        self,
        organization_id: str,
        idempotency_key: str,
        actor_id: str,
        action: str,
        safe_result: dict[str, Any],
    ) -> str:
        operation_id = sha256(
            f"L2-W4-OPERATION\n{organization_id}\n{idempotency_key}".encode()
        ).hexdigest()
        rendered = json.dumps(safe_result, sort_keys=True, default=str).encode()
        with self._sessions() as session:
            existing = session.execute(
                select(OPERATION_AUDIT.c.action).where(
                    OPERATION_AUDIT.c.organization_id == organization_id,
                    OPERATION_AUDIT.c.idempotency_key == idempotency_key,
                )
            ).scalar_one_or_none()
            if existing is not None:
                if existing != action:
                    raise ValueError("L2-OPERATION-IDEMPOTENCY-CONFLICT")
                return operation_id
            session.execute(
                insert(OPERATION_AUDIT).values(
                    organization_id=organization_id,
                    operation_id=operation_id,
                    idempotency_key=idempotency_key,
                    actor_id=actor_id,
                    action=action,
                    safe_result=rendered,
                    recorded_at=datetime.now(UTC),
                )
            )
            session.commit()
        return operation_id

    @staticmethod
    def _values(reference: ArtifactCatalogReferenceV2) -> dict[str, Any]:
        return {
            "organization_id": reference.organization_id,
            "catalog_id": reference.catalog_id,
            "idempotency_key": reference.idempotency_key,
            "artifact_id": str(reference.artifact.artifact_id),
            "artifact_kind": reference.artifact.artifact_kind,
            "artifact_version": reference.artifact.artifact_version,
            "producer_module": reference.producer_module,
            "lifecycle_state": reference.lifecycle_state.value,
            "publication_state": reference.publication_state.value,
            "plaintext_checksum": reference.plaintext_checksum,
            "plaintext_size": reference.plaintext_size,
            "ciphertext_checksum": reference.encryption.ciphertext_checksum,
            "media_type": reference.media_type,
            "storage_reference": reference.storage_reference,
            "encryption_mode": reference.encryption.mode,
            "encryption_key_version": reference.encryption.key_version,
            "safe_metadata": reference.model_dump_json().encode(),
            "retention_class": reference.retention_class,
            "revision": reference.revision,
            "created_at": reference.created_at,
            "committed_at": reference.committed_at,
            "visible_at": reference.visible_at,
        }


__all__ = ["SqlArtifactCatalog"]
