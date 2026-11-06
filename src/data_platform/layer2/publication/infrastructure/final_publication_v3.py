"""Idempotent V3 bridge that verifies decrypted plaintext before completion."""

from collections.abc import Callable
from hashlib import sha256
from typing import Literal

from data_platform.layer2.contracts.v3 import (
    ArtifactReceiptV3,
    BatchCommitReceiptV3,
    FinalPublicationCommitRequestV3,
    PublicationLifecycleCommandV3,
)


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


__all__ = ["FinalPublicationBridgeV3"]
