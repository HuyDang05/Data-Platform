"""Encrypted shared-object adapters for M02, M03 and M04 content ports."""

from __future__ import annotations

import io
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from typing import BinaryIO
from uuid import uuid4

from data_platform.layer2_processing.artifact_store.infrastructure.encryption import (
    EncryptedContent,
    EnvelopeCipher,
)
from data_platform.layer2_processing.artifact_store.infrastructure.storage import ObjectStore
from data_platform.layer2_processing.contracts.v2 import EncryptionMetadataV2
from data_platform.layer2_processing.m02_ingestion.ports import StagedContent
from data_platform.layer2_processing.m03_document_extraction.ports import ContentReceipt


class _EncryptedBlobs:
    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher, namespace: str) -> None:
        self.objects, self.cipher, self.namespace = objects, cipher, namespace

    def put(self, organization_id: str, key: str, payload: bytes) -> str:
        encrypted = self.cipher.encrypt(payload, aad=self._aad(organization_id, key))
        body, metadata = self._keys(organization_id, key)
        self.objects.put(
            body, encrypted.ciphertext, {"sha256": encrypted.metadata.ciphertext_checksum}
        )
        metadata_body = encrypted.metadata.model_dump_json().encode()
        self.objects.put(metadata, metadata_body, {"sha256": sha256(metadata_body).hexdigest()})
        return sha256(payload).hexdigest()

    def get(self, organization_id: str, key: str) -> bytes:
        body, metadata = self._keys(organization_id, key)
        return self.cipher.decrypt(
            EncryptedContent(
                self.objects.get(body),
                EncryptionMetadataV2.model_validate_json(self.objects.get(metadata)),
            ),
            aad=self._aad(organization_id, key),
        )

    def delete(self, organization_id: str, key: str) -> bool:
        body, metadata = self._keys(organization_id, key)
        exists = self.objects.head(body) is not None
        if exists:
            self.objects.delete(body)
            self.objects.delete(metadata)
        return exists

    def exists(self, organization_id: str, key: str) -> bool:
        return self.objects.head(self._keys(organization_id, key)[0]) is not None

    def _keys(self, organization_id: str, key: str) -> tuple[str, str]:
        tenant = sha256(organization_id.encode()).hexdigest()
        prefix = f"layer2/{tenant}/{self.namespace}/{key}"
        return f"{prefix}.ciphertext", f"{prefix}.metadata.json"

    def _aad(self, organization_id: str, key: str) -> bytes:
        return f"L2-W4-MODULE-CONTENT\0{self.namespace}\0{organization_id}\0{key}".encode()


class ObjectRawContentStore:
    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher) -> None:
        self.blobs = _EncryptedBlobs(objects, cipher, "m02-content")

    def stage(self, organization_id: str, content_key: str, content: bytes) -> StagedContent:
        checksum = sha256(content).hexdigest()
        if self.blobs.exists(organization_id, content_key):
            if sha256(self.blobs.get(organization_id, content_key)).hexdigest() != checksum:
                raise ValueError("L2-M02-CONTENT-KEY-CONFLICT")
        else:
            self.blobs.put(organization_id, content_key, content)
        return StagedContent(content_key, checksum, len(content), datetime.now(UTC))

    def open(self, organization_id: str, content_key: str) -> io.BytesIO:
        return io.BytesIO(self.blobs.get(organization_id, content_key))

    def delete_orphan(self, organization_id: str, content_key: str) -> bool:
        return self.blobs.delete(organization_id, content_key)


class ObjectNormalizationContentStore:
    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher) -> None:
        self.blobs = _EncryptedBlobs(objects, cipher, "m04-content")

    def stage(self, organization_id: str, payload: bytes) -> tuple[str, str, int]:
        key = f"staging-{uuid4().hex}"
        checksum = self.blobs.put(organization_id, key, payload)
        return key, checksum, len(payload)

    def seal(self, organization_id: str, staging_key: str, checksum: str) -> str:
        payload = self.blobs.get(organization_id, staging_key)
        if sha256(payload).hexdigest() != checksum:
            raise ValueError("L2-M04-CONTENT-CHECKSUM-MISMATCH")
        if not self.blobs.exists(organization_id, checksum):
            self.blobs.put(organization_id, checksum, payload)
        self.blobs.delete(organization_id, staging_key)
        return checksum

    @contextmanager
    def open(self, organization_id: str, content_key: str) -> Iterator[BinaryIO]:
        with io.BytesIO(self.blobs.get(organization_id, content_key)) as stream:
            yield stream

    def discard(self, organization_id: str, staging_key: str) -> None:
        self.blobs.delete(organization_id, staging_key)


class ObjectExtractionContentStore:
    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher) -> None:
        self.blobs = _EncryptedBlobs(objects, cipher, "m03-content")
        self._sealed: set[tuple[str, str]] = set()
        self._raw_references: dict[str, bytes] = {}

    def stage(self, organization_id: str, kind: str, content_key: str) -> ContentReceipt:
        if not self.blobs.exists(organization_id, content_key):
            self.blobs.put(organization_id, content_key, b"")
        return self._receipt(organization_id, kind, content_key, sealed=False)

    def append(self, organization_id: str, content_key: str, content: bytes) -> ContentReceipt:
        if (organization_id, content_key) in self._sealed:
            raise ValueError("L2-M03-CONTENT-SEALED")
        current = (
            self.blobs.get(organization_id, content_key)
            if self.blobs.exists(organization_id, content_key)
            else b""
        )
        self.blobs.put(organization_id, content_key, current + content)
        return self._receipt(organization_id, "RAW", content_key, sealed=False)

    def seal(self, organization_id: str, content_key: str) -> ContentReceipt:
        self._sealed.add((organization_id, content_key))
        receipt = self._receipt(organization_id, "RAW", content_key, sealed=True)
        if content_key.split("/", 1)[0].upper() == "RAW":
            self._raw_references[receipt.checksum_sha256] = self.blobs.get(
                organization_id, content_key
            )
        return receipt

    def open(self, organization_id: str, content_key: str) -> BinaryIO:
        return io.BytesIO(self.blobs.get(organization_id, content_key))

    def read_range(self, organization_id: str, content_key: str, start: int, end: int) -> bytes:
        return self.blobs.get(organization_id, content_key)[start:end]

    def delete_orphan(self, organization_id: str, content_key: str) -> bool:
        if (organization_id, content_key) in self._sealed:
            return False
        return self.blobs.delete(organization_id, content_key)

    def read_raw_reference(self, reference: str) -> bytes:
        checksum = reference.removeprefix("m03-raw://")
        if not reference.startswith("m03-raw://") or len(checksum) != 64:
            raise ValueError("L2-M03-RAW-REFERENCE-INVALID")
        try:
            return self._raw_references[checksum]
        except KeyError as error:
            raise ValueError("L2-M03-NOT-FOUND") from error

    def _receipt(
        self, organization_id: str, kind: str, content_key: str, *, sealed: bool
    ) -> ContentReceipt:
        payload = self.blobs.get(organization_id, content_key)
        return ContentReceipt(
            organization_id=organization_id,
            kind=kind,  # type: ignore[arg-type]
            content_key=content_key,
            checksum_sha256=sha256(payload).hexdigest(),
            size_bytes=len(payload),
            sealed=sealed,
            recorded_at=datetime.now(UTC),
        )


__all__ = [
    "ObjectExtractionContentStore",
    "ObjectNormalizationContentStore",
    "ObjectRawContentStore",
]
