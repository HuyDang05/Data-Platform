import base64
from hashlib import sha256

import pytest

from data_platform.layer2_processing.artifact_store.infrastructure.encryption import (
    EncryptedContent,
    EnvelopeCipher,
)

pytestmark = [pytest.mark.security, pytest.mark.tc("TC-SEC-004"), pytest.mark.req("NFR-02")]


def flipped(value: bytes) -> bytes:
    return bytes([value[0] ^ 1]) + value[1:]


@pytest.mark.parametrize(
    "component", ["ciphertext", "content_nonce", "wrap_nonce", "wrapped_key", "key", "aad"]
)
def test_every_authenticated_component_rejects_one_bit_corruption(component: str) -> None:
    cipher = EnvelopeCipher(b"k" * 32, "test-v1")
    plaintext, aad = b"synthetic-source-value", b"tenant-A"
    encrypted = cipher.encrypt(plaintext, aad=aad)
    assert cipher.decrypt(encrypted, aad=aad) == plaintext
    if component == "ciphertext":
        damaged = flipped(encrypted.ciphertext)
        # Update outer checksum so the authentication tag, rather than checksum, detects tampering.
        encrypted = EncryptedContent(
            damaged,
            encrypted.metadata.model_copy(
                update={"ciphertext_checksum": sha256(damaged).hexdigest()}
            ),
        )
    elif component in {"content_nonce", "wrap_nonce", "wrapped_key"}:
        encoded = getattr(encrypted.metadata, component)
        damaged = base64.b64encode(flipped(base64.b64decode(encoded))).decode()
        encrypted = EncryptedContent(
            encrypted.ciphertext, encrypted.metadata.model_copy(update={component: damaged})
        )
    elif component == "key":
        cipher = EnvelopeCipher(b"j" * 32, "test-v1")
    else:
        aad = b"tenant-B"
    with pytest.raises(ValueError, match="AUTHENTICATION-FAILED"):
        cipher.decrypt(encrypted, aad=aad)
