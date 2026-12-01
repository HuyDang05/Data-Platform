"""AES-256-GCM envelope encryption with versioned KEK and authenticated metadata."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from hashlib import sha256

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from data_platform.layer2_processing.contracts.v2 import EncryptionMetadataV2


@dataclass(frozen=True, slots=True)
class EncryptedContent:
    ciphertext: bytes
    metadata: EncryptionMetadataV2


class EnvelopeCipher:
    def __init__(self, master_key: bytes, key_version: str) -> None:
        if len(master_key) != 32:
            raise ValueError("L2-ENCRYPTION-MASTER-KEY-MUST-BE-32-BYTES")
        if not key_version.strip():
            raise ValueError("L2-ENCRYPTION-KEY-VERSION-REQUIRED")
        self._master_key = bytes(master_key)
        self.key_version = key_version

    def encrypt(self, plaintext: bytes, *, aad: bytes) -> EncryptedContent:
        data_key, content_nonce, wrap_nonce = os.urandom(32), os.urandom(12), os.urandom(12)
        ciphertext = AESGCM(data_key).encrypt(content_nonce, plaintext, aad)
        wrapped_key = AESGCM(self._master_key).encrypt(wrap_nonce, data_key, aad)
        return EncryptedContent(
            ciphertext=ciphertext,
            metadata=EncryptionMetadataV2(
                mode="AES_256_GCM_ENVELOPE",
                key_version=self.key_version,
                wrapped_key=base64.b64encode(wrapped_key).decode("ascii"),
                wrap_nonce=base64.b64encode(wrap_nonce).decode("ascii"),
                content_nonce=base64.b64encode(content_nonce).decode("ascii"),
                ciphertext_checksum=sha256(ciphertext).hexdigest(),
            ),
        )

    def decrypt(self, encrypted: EncryptedContent, *, aad: bytes) -> bytes:
        if sha256(encrypted.ciphertext).hexdigest() != encrypted.metadata.ciphertext_checksum:
            raise ValueError("L2-ARTIFACT-CIPHERTEXT-CHECKSUM-MISMATCH")
        try:
            data_key = AESGCM(self._master_key).decrypt(
                base64.b64decode(encrypted.metadata.wrap_nonce),
                base64.b64decode(encrypted.metadata.wrapped_key),
                aad,
            )
            return AESGCM(data_key).decrypt(
                base64.b64decode(encrypted.metadata.content_nonce), encrypted.ciphertext, aad
            )
        except Exception as error:
            raise ValueError("L2-ARTIFACT-AUTHENTICATION-FAILED") from error


__all__ = ["EncryptedContent", "EnvelopeCipher"]
