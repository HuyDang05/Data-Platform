"""Idempotent V3 bridge that verifies decrypted plaintext before completion."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal, Protocol

from data_platform.layer2.contracts.v2 import ArtifactCatalogReferenceV2
from data_platform.layer2.contracts.v3 import (
    ArtifactReceiptV3,
    BatchCommitReceiptV3,
    FinalPublicationCommitRequestV3,
    PublicationLifecycleCommandV3,
    publication_entries_root,
)


@dataclass(frozen=True, slots=True)
class FinalPublicationArtifactV3:
    catalog_id: str
    artifact_id: str
    artifact_version: int
    payload_checksum: str
    size_bytes: int
    retention_class: str


class DurableArtifactReader(Protocol):
    def resolve(self, organization_id: str, catalog_id: str) -> ArtifactCatalogReferenceV2: ...
    def open(self, organization_id: str, catalog_id: str) -> object: ...


class FinalPublicationBridgeV3:
    def __init__(
        self,
        receipts: dict[tuple[str, str], tuple[ArtifactReceiptV3, ...]] | None = None,
        plaintext_reader: Callable[[ArtifactReceiptV3], bytes] | None = None,
    ) -> None:
        self._receipts = receipts or {}
        self._plaintext_reader = plaintext_reader
        self._batches: dict[tuple[str, str], BatchCommitReceiptV3] = {}
        self.lifecycle: list[PublicationLifecycleCommandV3] = []

    def prepare_commit(self, request: FinalPublicationCommitRequestV3) -> BatchCommitReceiptV3:
        key = (request.organization_id, request.publication_key)
        existing = self._batches.get(key)
        if existing is not None:
            return existing
        receipts = self._receipts.get(key, ())
        identities: set[tuple[str, int]] = set()
        for receipt in receipts:
            identity = (receipt.artifact_id, receipt.artifact_version)
            if (
                receipt.organization_id != request.organization_id
                or receipt.publication_key != request.publication_key
                or receipt.manifest_id != request.desired_manifest_ref.id
                or receipt.manifest_checksum != request.desired_manifest_checksum
                or identity in identities
            ):
                raise ValueError("durable receipt binding mismatch")
            identities.add(identity)
            if receipt.environment_kind != "DEVELOPMENT":
                if self._plaintext_reader is None:
                    raise ValueError(
                        "production-like receipts require decrypted plaintext verifier"
                    )
                plaintext = self._plaintext_reader(receipt)
                if (
                    len(plaintext) != receipt.size_bytes
                    or sha256(plaintext).hexdigest() != receipt.payload_checksum
                ):
                    raise ValueError("decrypted plaintext checksum or size mismatch")
        state: Literal["PENDING", "COMPLETE"] = (
            "COMPLETE" if len(receipts) == request.entries_count else "PENDING"
        )
        batch = BatchCommitReceiptV3(
            publication_key=request.publication_key,
            manifest_ref=request.desired_manifest_ref,
            receipt_set_root=request.entries_root if state == "COMPLETE" else "0" * 64,
            receipt_set_count=len(receipts),
            desired_entries_root=request.entries_root,
            desired_entries_count=request.entries_count,
            commit_state=state,
        )
        self._batches[key] = batch
        return batch

    def get_commit_status(
        self, organization_id: str, publication_key: str
    ) -> BatchCommitReceiptV3 | None:
        return self._batches.get((organization_id, publication_key))

    def read_receipts(
        self,
        organization_id: str,
        publication_key: str,
        cursor: str | None = None,
        limit: int = 500,
    ) -> tuple[tuple[ArtifactReceiptV3, ...], str | None]:
        values = self._receipts.get((organization_id, publication_key), ())
        start = int(cursor or 0)
        page = values[start : start + min(limit, 500)]
        next_cursor = str(start + len(page)) if start + len(page) < len(values) else None
        return page, next_cursor

    def apply_lifecycle(self, command: PublicationLifecycleCommandV3) -> None:
        self.lifecycle.append(command)

    def resolve_manifest_binding(
        self, organization_id: str, publication_key: str
    ) -> BatchCommitReceiptV3 | None:
        return self.get_commit_status(organization_id, publication_key)


class DurableFinalPublicationBridgeV3(FinalPublicationBridgeV3):
    """V3 bridge over encrypted Layer 2 artifacts; this is not Layer 3 acceptance."""

    def __init__(
        self,
        artifacts: DurableArtifactReader,
        entries_reader: Callable[
            [FinalPublicationCommitRequestV3], tuple[FinalPublicationArtifactV3, ...]
        ],
        *,
        environment_kind: Literal["DEVELOPMENT", "PRODUCTION_LIKE"],
        adapter_id: str = "layer2-durable-artifact-bridge-v3",
    ) -> None:
        self._artifacts = artifacts
        self._entries_reader = entries_reader
        self._environment_kind = environment_kind
        self._adapter_id = adapter_id
        self._plaintext: dict[str, bytes] = {}
        super().__init__(plaintext_reader=lambda receipt: self._plaintext[receipt.receipt_id])

    def prepare_commit(self, request: FinalPublicationCommitRequestV3) -> BatchCommitReceiptV3:
        existing = self.get_commit_status(request.organization_id, request.publication_key)
        if existing is not None:
            return existing
        entries = self._entries_reader(request)
        root = publication_entries_root(
            tuple(
                (
                    entry.artifact_id,
                    entry.artifact_version,
                    entry.payload_checksum,
                    entry.size_bytes,
                )
                for entry in entries
            )
        )
        if len(entries) != request.entries_count or root != request.entries_root:
            raise ValueError("durable bridge manifest entry set mismatch")
        receipts: list[ArtifactReceiptV3] = []
        for entry in entries:
            reference = self._artifacts.resolve(request.organization_id, entry.catalog_id)
            payload = self._artifacts.open(request.organization_id, entry.catalog_id).read()  # type: ignore[attr-defined]
            if (
                reference.organization_id != request.organization_id
                or str(reference.artifact.artifact_id) != entry.artifact_id
                or reference.artifact.artifact_version != entry.artifact_version
                or reference.plaintext_checksum != entry.payload_checksum
                or reference.plaintext_size != entry.size_bytes
                or len(payload) != entry.size_bytes
                or sha256(payload).hexdigest() != entry.payload_checksum
            ):
                raise ValueError("durable artifact identity/plaintext mismatch")
            receipt_id = sha256(
                f"L2-FINAL-RECEIPT-V3\0{request.publication_key}\0{entry.catalog_id}".encode()
            ).hexdigest()
            self._plaintext[receipt_id] = payload
            receipts.append(
                ArtifactReceiptV3(
                    receipt_id=receipt_id,
                    organization_id=request.organization_id,
                    publication_key=request.publication_key,
                    manifest_id=request.desired_manifest_ref.id,
                    manifest_checksum=request.desired_manifest_checksum,
                    artifact_id=entry.artifact_id,
                    artifact_version=entry.artifact_version,
                    payload_checksum=entry.payload_checksum,
                    size_bytes=entry.size_bytes,
                    durable_reference=reference.storage_reference,
                    retention_class=entry.retention_class,
                    committed_at=reference.committed_at or datetime.now(UTC),
                    adapter_id=self._adapter_id,
                    environment_kind=self._environment_kind,
                )
            )
        self._receipts[(request.organization_id, request.publication_key)] = tuple(receipts)
        return super().prepare_commit(request)


__all__ = [
    "DurableFinalPublicationBridgeV3",
    "FinalPublicationArtifactV3",
    "FinalPublicationBridgeV3",
]
