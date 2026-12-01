"""Encrypted shared-object content store for production-like M05 runtime profiles."""

from hashlib import sha256

from data_platform.layer2_processing.artifact_store.infrastructure.encryption import (
    EncryptedContent,
    EnvelopeCipher,
)
from data_platform.layer2_processing.artifact_store.infrastructure.storage import ObjectStore
from data_platform.layer2_processing.contracts.v2 import EncryptionMetadataV2


class ObjectResolutionContentStore:
    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher) -> None:
        self.objects, self.cipher = objects, cipher

    def stage(self, organization_id: str, checksum: str, payload: bytes) -> str:
        if sha256(payload).hexdigest() != checksum:
            raise ValueError("content checksum mismatch")
        body_key, metadata_key = self._keys(organization_id, checksum)
        if self.objects.head(body_key) is None:
            encrypted = self.cipher.encrypt(payload, aad=self._aad(organization_id, checksum))
            self.objects.put(
                body_key,
                encrypted.ciphertext,
                {"sha256": encrypted.metadata.ciphertext_checksum},
            )
            metadata = encrypted.metadata.model_dump_json().encode()
            self.objects.put(
                metadata_key,
                metadata,
                {"sha256": sha256(metadata).hexdigest()},
            )
        return checksum

    def seal(self, organization_id: str, checksum: str) -> str:
        self.read(organization_id, checksum)
        marker = self._keys(organization_id, checksum)[0] + ".sealed"
        if self.objects.head(marker) is None:
            self.objects.put(marker, b"", {"sha256": sha256(b"").hexdigest()})
        return checksum

    def cleanup(self, organization_id: str, referenced: set[str]) -> int:
        tenant = sha256(organization_id.encode()).hexdigest()
        prefix = f"layer2/{tenant}/m05-content/"
        removed = 0
        for item in self.objects.list(prefix, 1000):
            checksum = item.key.removeprefix(prefix).split(".", 1)[0]
            if checksum in referenced or self.objects.head(f"{prefix}{checksum}.ciphertext.sealed"):
                continue
            self.objects.delete(item.key)
            removed += 1
        return removed

    def read(self, organization_id: str, checksum: str) -> bytes:
        body_key, metadata_key = self._keys(organization_id, checksum)
        ciphertext = self.objects.get(body_key)
        metadata = EncryptionMetadataV2.model_validate_json(self.objects.get(metadata_key))
        payload = self.cipher.decrypt(
            EncryptedContent(ciphertext, metadata), aad=self._aad(organization_id, checksum)
        )
        if sha256(payload).hexdigest() != checksum:
            raise ValueError("L2-M05-CONTENT-CHECKSUM-MISMATCH")
        return payload

    @staticmethod
    def _keys(organization_id: str, checksum: str) -> tuple[str, str]:
        tenant = sha256(organization_id.encode()).hexdigest()
        prefix = f"layer2/{tenant}/m05-content/{checksum}"
        return f"{prefix}.ciphertext", f"{prefix}.metadata.json"

    def _aad(self, organization_id: str, checksum: str) -> bytes:
        return f"L2-M05-CONTENT\0{organization_id}\0{checksum}\0{self.cipher.key_version}".encode()


__all__ = ["ObjectResolutionContentStore"]
