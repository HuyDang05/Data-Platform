from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from data_platform.layer2_processing.artifact_store.application import (
    ArtifactBackupService,
    ArtifactOperations,
    DurableArtifactService,
)
from data_platform.layer2_processing.artifact_store.infrastructure.db import SqlArtifactCatalog
from data_platform.layer2_processing.artifact_store.infrastructure.db.models import Base
from data_platform.layer2_processing.artifact_store.infrastructure.encryption import EnvelopeCipher
from data_platform.layer2_processing.artifact_store.infrastructure.storage import ObjectMetadata
from data_platform.layer2_processing.contracts.v1 import (
    CorrelationContextV1,
    ImmutableArtifactReferenceV1,
    ProcessingContextV1,
    ProvenanceReferenceV1,
    artifact_idempotency_key,
)
from data_platform.layer2_processing.contracts.v2 import (
    Layer2PublicationState,
    PublicationAcknowledgementV2,
    StageArtifactRequestV2,
)


class MemoryObjects:
    def __init__(self) -> None:
        self.values: dict[str, tuple[bytes, dict[str, str]]] = {}

    def put(self, key: str, body: bytes, metadata: dict[str, str]) -> None:
        self.values[key] = (body, metadata)

    def get(self, key: str) -> bytes:
        return self.values[key][0]

    def head(self, key: str) -> ObjectMetadata | None:
        value = self.values.get(key)
        return (
            None
            if value is None
            else ObjectMetadata(key, len(value[0]), value[1].get("sha256", ""))
        )

    def delete(self, key: str) -> None:
        self.values.pop(key, None)

    def list(self, prefix: str, limit: int) -> tuple[ObjectMetadata, ...]:
        return tuple(self.head(key) for key in sorted(self.values) if key.startswith(prefix))[
            :limit
        ]  # type: ignore[misc,return-value]


def _runtime() -> tuple[DurableArtifactService, ArtifactOperations, MemoryObjects]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: Any, _: Any) -> None:
        dbapi_connection.execute("ATTACH DATABASE ':memory:' AS layer2_processing")

    Base.metadata.create_all(engine)
    catalog = SqlArtifactCatalog(lambda: Session(engine))
    objects = MemoryObjects()
    service = DurableArtifactService(catalog, objects, EnvelopeCipher(b"m" * 32, "kek-v1"))
    return service, ArtifactOperations(service, catalog, objects), objects


def _request(content: bytes) -> StageArtifactRequestV2:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=1),
        artifact_kind="ENTITY_RESOLUTION_BATCH",
        artifact_version=1,
        checksum_sha256=sha256(content).hexdigest(),
    )
    return StageArtifactRequestV2(
        context=ProcessingContextV1(
            organization_id="org-wave4",
            execution_id=UUID(int=2),
            requested_at=datetime(2026, 11, 3, tzinfo=UTC),
            correlation=CorrelationContextV1(correlation_id=UUID(int=3)),
        ),
        artifact=artifact,
        provenance=ProvenanceReferenceV1(source_artifacts=(artifact,)),
        producer_module="L2-M05",
        media_type="application/json",
        size_bytes=len(content),
        idempotency_key=artifact_idempotency_key("org-wave4", artifact),
    )


def test_stage_verify_commit_read_and_reconcile_are_durable_and_idempotent() -> None:
    service, operations, objects = _runtime()
    content = b'{"synthetic":true}'
    request = _request(content)

    staged = service.stage(request, content)
    assert service.stage(request, content).catalog_id == staged.catalog_id
    with pytest.raises(ValueError, match="NOT-READABLE"):
        service.open("org-wave4", staged.catalog_id)

    verified = service.verify("org-wave4", staged.catalog_id)
    committed = service.commit("org-wave4", verified.catalog_id)
    assert committed.publication_state == Layer2PublicationState.BLOCKED_INCOMPLETE_LAYER2
    assert service.open("org-wave4", committed.catalog_id).read() == content
    assert operations.reconcile("org-wave4") == ()

    objects.delete(service._object_key("org-wave4", committed.catalog_id))
    assert operations.reconcile("org-wave4")[0]["code"] == "MISSING_OBJECT"


def test_outbox_ack_backup_restore_and_reconciliation_failure_modes() -> None:
    service, operations, objects = _runtime()
    content = b'{"fixture":"publication-recovery"}'
    committed = service.commit(
        "org-wave4",
        service.verify(
            "org-wave4", service.stage(_request(content), content).catalog_id
        ).catalog_id,
    )
    handoff = service.catalog.pending_outbox("org-wave4")[0]
    acknowledgement = PublicationAcknowledgementV2(
        acknowledgement_id=sha256(b"ack-1").hexdigest(),
        organization_id="org-wave4",
        handoff_id=handoff.handoff_id,
        consumer_id="checkpoint-contract-consumer",
        accepted=False,
        reason_code="INCOMPLETE_LAYER2",
        acknowledged_at=datetime.now(UTC),
    )
    service.acknowledge(acknowledgement)
    service.acknowledge(acknowledgement)
    assert service.catalog.operations_snapshot("org-wave4")["outbox_depth"] == 0

    backup = ArtifactBackupService(service.catalog, service)
    manifest = backup.create_manifest("org-wave4")
    assert backup.restore_drill("org-wave4", manifest["backup_id"])["verified_artifacts"] == 1
    assert service.catalog.latest_backup("org-wave4")["state"] == "VERIFIED"

    orphan_key = service._object_key("org-wave4", "f" * 64)
    objects.put(orphan_key, b"orphan", {"sha256": sha256(b"orphan").hexdigest()})
    assert "ORPHAN_OBJECT" in {
        item["code"] for item in operations.reconcile("org-wave4", dry_run=False)
    }

    object_key = service._object_key("org-wave4", committed.catalog_id)
    ciphertext, metadata = objects.values[object_key]
    objects.values[object_key] = (ciphertext + b"tampered", metadata)
    assert "CIPHERTEXT_CHECKSUM_MISMATCH" in {
        item["code"] for item in operations.reconcile("org-wave4")
    }
