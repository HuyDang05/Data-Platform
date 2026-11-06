"""Encrypted object storage for protected M06 payloads."""

from hashlib import sha256

from data_platform.layer2.contracts.v2 import EncryptionMetadataV2
from data_platform.layer2.publication.infrastructure.encryption import (
    EncryptedContent,
    EnvelopeCipher,
)
from data_platform.layer2.publication.infrastructure.storage import ObjectStore
from data_platform.layer2.semantic_enrichment.ports.content import ProtectedContent


class ObjectSemanticContentStore:
    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher) -> None:
        self._objects, self._cipher = objects, cipher

    def stage(
        self,
        organization_id: str,
        content: bytes,
        *,
        content_checksum: str,
        encryption_key_ref: str,
    ) -> ProtectedContent:
        if sha256(content).hexdigest() != content_checksum:
            raise ValueError("semantic content checksum mismatch")
        body_key, metadata_key = self._keys(organization_id, content_checksum)
        encrypted = self._cipher.encrypt(content, aad=self._aad(organization_id, content_checksum))
        self._objects.put(
            body_key, encrypted.ciphertext, {"sha256": encrypted.metadata.ciphertext_checksum}
        )
        metadata = encrypted.metadata.model_dump_json().encode()
        self._objects.put(metadata_key, metadata, {"sha256": sha256(metadata).hexdigest()})
        return ProtectedContent(organization_id, body_key, content_checksum, encryption_key_ref)

    def read(self, value: ProtectedContent) -> bytes:
        expected_body, metadata_key = self._keys(value.organization_id, value.checksum)
        if value.content_ref != expected_body:
            raise PermissionError("semantic content reference is outside tenant namespace")
        ciphertext = self._objects.get(expected_body)
        metadata = EncryptionMetadataV2.model_validate_json(self._objects.get(metadata_key))
        content = self._cipher.decrypt(
            EncryptedContent(ciphertext, metadata),
            aad=self._aad(value.organization_id, value.checksum),
        )
        if sha256(content).hexdigest() != value.checksum:
            raise ValueError("L2-M06-CONTENT-CHECKSUM-MISMATCH")
        return content

    def delete_reference(self, value: ProtectedContent) -> None:
        body_key, metadata_key = self._keys(value.organization_id, value.checksum)
        if value.content_ref != body_key:
            raise PermissionError("semantic content reference is outside tenant namespace")
        self._objects.delete(body_key)
        self._objects.delete(metadata_key)

    @staticmethod
    def _keys(organization_id: str, checksum: str) -> tuple[str, str]:
        tenant = sha256(organization_id.encode()).hexdigest()
        prefix = f"layer2/{tenant}/m06-content/{checksum}"
        return f"{prefix}.ciphertext", f"{prefix}.metadata.json"

    def _aad(self, organization_id: str, checksum: str) -> bytes:
        return f"L2-M06-CONTENT\0{organization_id}\0{checksum}\0{self._cipher.key_version}".encode()
