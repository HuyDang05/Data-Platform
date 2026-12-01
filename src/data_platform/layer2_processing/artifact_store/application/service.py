"""Encrypted artifact staging, durable commit, reference-only handoff and reads."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal, cast

from data_platform.layer2_processing.artifact_store.infrastructure.db import SqlArtifactCatalog
from data_platform.layer2_processing.artifact_store.infrastructure.encryption import (
    EncryptedContent,
    EnvelopeCipher,
)
from data_platform.layer2_processing.artifact_store.infrastructure.storage import ObjectStore
from data_platform.layer2_processing.contracts.v1 import artifact_idempotency_key
from data_platform.layer2_processing.contracts.v2 import (
    ArtifactCatalogReferenceV2,
    ArtifactLifecycleState,
    Layer2PublicationState,
    Layer3HandoffV2,
    PublicationAcknowledgementV2,
    StageArtifactRequestV2,
)

from .lifecycle import publication_gate, readable, require_transition


def _digest(*parts: object) -> str:
    return sha256("\n".join(str(item) for item in parts).encode()).hexdigest()


class DurableArtifactService:
    def __init__(
        self,
        catalog: SqlArtifactCatalog,
        objects: ObjectStore,
        cipher: EnvelopeCipher,
        *,
        completed_modules: frozenset[str] = frozenset(
            {"L2-M01", "L2-M02", "L2-M03", "L2-M04", "L2-M05"}
        ),
    ) -> None:
        self.catalog, self.objects, self.cipher = catalog, objects, cipher
        self.completed_modules = completed_modules

    def stage(self, request: StageArtifactRequestV2, content: bytes) -> ArtifactCatalogReferenceV2:
        expected_key = artifact_idempotency_key(request.context.organization_id, request.artifact)
        if request.idempotency_key != expected_key:
            raise ValueError("L2-ARTIFACT-IDEMPOTENCY-KEY-MISMATCH")
        if len(content) != request.size_bytes:
            raise ValueError("L2-ARTIFACT-SIZE-MISMATCH")
        if sha256(content).hexdigest() != request.artifact.checksum_sha256:
            raise ValueError("L2-ARTIFACT-CHECKSUM-MISMATCH")
        existing = self.catalog.get_by_idempotency(
            request.context.organization_id, request.idempotency_key
        )
        if existing is not None:
            if existing.plaintext_checksum != request.artifact.checksum_sha256:
                raise ValueError("L2-ARTIFACT-IDEMPOTENCY-CONFLICT")
            return existing
        catalog_id = _digest(
            "L2-W4-ARTIFACT-CATALOG-V2",
            request.context.organization_id,
            request.producer_module,
            request.artifact.artifact_id,
            request.artifact.artifact_version,
            request.artifact.checksum_sha256,
        )
        aad = self._aad(request.context.organization_id, catalog_id)
        encrypted = self.cipher.encrypt(content, aad=aad)
        object_key = self._object_key(request.context.organization_id, catalog_id)
        self.objects.put(
            object_key,
            encrypted.ciphertext,
            {"sha256": encrypted.metadata.ciphertext_checksum, "catalog-id": catalog_id},
        )
        reference = ArtifactCatalogReferenceV2(
            catalog_id=catalog_id,
            organization_id=request.context.organization_id,
            artifact=request.artifact,
            producer_module=request.producer_module,
            lifecycle_state=ArtifactLifecycleState.STAGED,
            publication_state=Layer2PublicationState.INTERMEDIATE_READY,
            media_type=request.media_type,
            plaintext_size=request.size_bytes,
            plaintext_checksum=request.artifact.checksum_sha256,
            storage_reference=f"artifact-object://{catalog_id}",
            encryption=encrypted.metadata,
            idempotency_key=request.idempotency_key,
            retention_class=request.retention_class,
            provenance=request.provenance,
            revision=0,
            created_at=datetime.now(UTC),
        )
        self.catalog.insert_staged(reference)
        return self.catalog.get(reference.organization_id, catalog_id) or reference

    def verify(self, organization_id: str, catalog_id: str) -> ArtifactCatalogReferenceV2:
        reference = self._required(organization_id, catalog_id)
        if reference.lifecycle_state == ArtifactLifecycleState.VERIFIED:
            return reference
        require_transition(reference.lifecycle_state, ArtifactLifecycleState.VERIFIED)
        head = self.objects.head(self._object_key(organization_id, catalog_id))
        if head is None:
            raise ValueError("L2-ARTIFACT-OBJECT-MISSING")
        if head.checksum and head.checksum != reference.encryption.ciphertext_checksum:
            raise ValueError("L2-ARTIFACT-CIPHERTEXT-CHECKSUM-MISMATCH")
        updated = reference.model_copy(
            update={
                "lifecycle_state": ArtifactLifecycleState.VERIFIED,
                "revision": reference.revision + 1,
            }
        )
        self.catalog.replace(updated, reference.revision)
        return updated

    def commit(self, organization_id: str, catalog_id: str) -> ArtifactCatalogReferenceV2:
        reference = self._required(organization_id, catalog_id)
        if reference.lifecycle_state == ArtifactLifecycleState.WAITING_PUBLICATION:
            return reference
        require_transition(reference.lifecycle_state, ArtifactLifecycleState.COMMITTED)
        require_transition(
            ArtifactLifecycleState.COMMITTED, ArtifactLifecycleState.WAITING_PUBLICATION
        )
        gate = publication_gate(self.completed_modules)
        committed = reference.model_copy(
            update={
                "lifecycle_state": ArtifactLifecycleState.WAITING_PUBLICATION,
                "publication_state": gate,
                "revision": reference.revision + 1,
                "committed_at": datetime.now(UTC),
            }
        )
        missing = cast(
            tuple[Literal["L2-M06", "L2-M07", "L2-M08"], ...],
            tuple(
                item
                for item in ("L2-M06", "L2-M07", "L2-M08")
                if item not in self.completed_modules
            ),
        )
        handoff = Layer3HandoffV2(
            handoff_id=_digest("L2-W4-HANDOFF-V2", organization_id, catalog_id, committed.revision),
            organization_id=organization_id,
            artifact=committed.artifact,
            catalog_id=catalog_id,
            publication_state=gate,
            lineage_root=_digest(
                "L2-W4-LINEAGE",
                committed.plaintext_checksum,
                committed.provenance.model_dump_json(),
            ),
            missing_modules=missing,
            created_at=datetime.now(UTC),
        )
        self.catalog.commit_with_outbox(committed, handoff)
        return committed

    def resolve(self, organization_id: str, catalog_id: str) -> ArtifactCatalogReferenceV2:
        return self._required(organization_id, catalog_id)

    def open(self, organization_id: str, catalog_id: str) -> io.BytesIO:
        reference = self._required(organization_id, catalog_id)
        if not readable(reference.lifecycle_state):
            raise ValueError("L2-ARTIFACT-NOT-READABLE")
        ciphertext = self.objects.get(self._object_key(organization_id, catalog_id))
        plaintext = self.cipher.decrypt(
            EncryptedContent(ciphertext, reference.encryption),
            aad=self._aad(organization_id, catalog_id),
        )
        if (
            len(plaintext) != reference.plaintext_size
            or sha256(plaintext).hexdigest() != reference.plaintext_checksum
        ):
            raise ValueError("L2-ARTIFACT-PLAINTEXT-INTEGRITY-FAILED")
        return io.BytesIO(plaintext)

    def acknowledge(self, acknowledgement: PublicationAcknowledgementV2) -> None:
        self.catalog.acknowledge(acknowledgement)

    def abort(self, organization_id: str, catalog_id: str, reason_code: str) -> None:
        reference = self._required(organization_id, catalog_id)
        require_transition(reference.lifecycle_state, ArtifactLifecycleState.FAILED)
        updated = reference.model_copy(
            update={
                "lifecycle_state": ArtifactLifecycleState.FAILED,
                "revision": reference.revision + 1,
            }
        )
        self.catalog.replace(updated, reference.revision)

    def delete_expired(self, organization_id: str, catalog_id: str) -> None:
        reference = self._required(organization_id, catalog_id)
        if reference.lifecycle_state != ArtifactLifecycleState.EXPIRED:
            raise ValueError("L2-ARTIFACT-RETENTION-DELETE-DENIED")
        self.objects.delete(self._object_key(organization_id, catalog_id))
        deleted = reference.model_copy(
            update={
                "lifecycle_state": ArtifactLifecycleState.DELETED,
                "revision": reference.revision + 1,
            }
        )
        self.catalog.replace(deleted, reference.revision)

    def _required(self, organization_id: str, catalog_id: str) -> ArtifactCatalogReferenceV2:
        reference = self.catalog.get(organization_id, catalog_id)
        if reference is None:
            raise ValueError("L2-ARTIFACT-NOT-FOUND")
        return reference

    def _aad(self, organization_id: str, catalog_id: str) -> bytes:
        return f"L2-W4-AES-GCM\0{organization_id}\0{catalog_id}\0{self.cipher.key_version}".encode()

    @staticmethod
    def _object_key(organization_id: str, catalog_id: str) -> str:
        tenant = sha256(organization_id.encode()).hexdigest()
        return f"layer2/{tenant}/objects/{catalog_id}.ciphertext"


__all__ = ["DurableArtifactService"]
